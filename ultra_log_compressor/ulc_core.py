"""
Ultra Log Compressor Core - Columnar Transformation Logic

Handles parsing, columnar transformation, and specialized encoding.
"""

import re
import struct
import pickle
import lzma
import json
from datetime import datetime, date
from typing import List, Dict, Any, Tuple
from collections import defaultdict, Counter

class LogParser:
    """Parses logs into structured fields."""
    
    # Apache/Nginx Combined Format
    COMBINED_REGEX = re.compile(
        r'^(?P<ip>[\d\.]+) '
        r'(?P<ident>\S+) '
        r'(?P<user>\S+) '
        r'\[(?P<timestamp>[^\]]+)\] '
        r'"(?P<method>\S+) (?P<path>\S+) (?P<proto>[^"]+)" '
        r'(?P<status>\d+) '
        r'(?P<size>\S+) '
        r'"(?P<referer>[^"]*)" '
        r'"(?P<useragent>[^"]*)"'
    )
    
    # LogFmt / Key-Value-ish (Simple)
    # 2025-02-01T... INFO service msg... key=value
    # Must have at least one key=value pair to be considered LogFmt to avoid false positives
    LOGFMT_REGEX = re.compile(
        r'^(?P<timestamp>\S+) (?P<level>\S+) (?P<service>\S+) (?P<message>.*?)(?P<kv_pairs> \S+=.*)+$'
    )

    # Generic Format: [Timestamp] Level Message
    # [08:00:01] AUTH INFO: User 1024 successfully logged in
    GENERIC_REGEX = re.compile(
        r'^\[(?P<timestamp>[^\]]+)\] (?P<service>\S+) (?P<level>\S+): (?P<message>.*)$'
    )

    def parse_line(self, line: str) -> Tuple[Dict[str, str], str]:
        # 1. Try JSON
        if line.strip().startswith('{'):
            try:
                data = json.loads(line)
                # Flatten simple nested dicts if needed, but for now assume flat-ish
                # Ensure all values are strings for consistency
                return {k: str(v) for k, v in data.items()}, 'json'
            except json.JSONDecodeError:
                pass

        # 2. Try Combined (Apache)
        match = self.COMBINED_REGEX.match(line)
        if match:
            return match.groupdict(), 'apache'

        # 3. Try Generic (Check BEFORE LogFmt to avoid false positives)
        match = self.GENERIC_REGEX.match(line)
        if match:
            return match.groupdict(), 'generic'
            
        # 4. Try LogFmt
        match = self.LOGFMT_REGEX.match(line)
        if match:
            data = match.groupdict()
            kv_str = data.pop('kv_pairs', '')
            if kv_str:
                # Extract key=value pairs
                for pair in kv_str.strip().split():
                    if '=' in pair:
                        k, v = pair.split('=', 1)
                        data[k] = v
            return data, 'logfmt'
            
        # 5. Fallback: Raw Message
        return {'raw_message': line.strip()}, 'raw'

class ColumnarTransformer:
    """Transforms list of log dicts into typed columns with delta/dict encoding."""
    
    def __init__(self):
        self.dictionaries = defaultdict(dict) # field -> {value: id}
        self.next_ids = defaultdict(lambda: 0)
        
    def _get_dict_id(self, field: str, value: str) -> int:
        if value not in self.dictionaries[field]:
            self.dictionaries[field][value] = self.next_ids[field]
            self.next_ids[field] += 1
        return self.dictionaries[field][value]
        
    def _parse_timestamp(self, ts: str) -> int:
        try:
            # Try Apache format: 01/Jan/2024:10:00:00 +0000
            if '/' in ts:
                ts_clean = ts.split()[0]
                dt = datetime.strptime(ts_clean, "%d/%b/%Y:%H:%M:%S")
                # Assume UTC for Apache if +0000, else ignore TZ for now
                # Return microseconds
                return int(dt.timestamp() * 1000000)
            
            # Try ISO format: 2025-02-01T10:00:00.070Z
            if 'T' in ts:
                # Simple ISO parser
                ts = ts.replace('Z', '+0000')
                if '.' in ts:
                    dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%f%z")
                else:
                    dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z")
                return int(dt.timestamp() * 1000000)
            
            # Try Time-only: 08:00:01 (Assume today UTC)
            if ':' in ts and len(ts) <= 8:
                try:
                    t = datetime.strptime(ts, "%H:%M:%S").time()
                    dt = datetime.combine(date.today(), t)
                    from datetime import timezone
                    dt = dt.replace(tzinfo=timezone.utc)
                    return int(dt.timestamp() * 1000000)
                except:
                    return 0

            return 0
        except:
            return 0
            
    def _parse_ip(self, ip: str) -> int:
        try:
            parts = [int(p) for p in ip.split('.')]
            return (parts[0] << 24) | (parts[1] << 16) | (parts[2] << 8) | parts[3]
        except:
            return 0

    def transform(self, parsed_logs: List[Dict[str, str]]) -> Tuple[Dict[str, bytes], Dict[str, str]]:
        """
        Convert parsed logs to binary columns.
        Returns (binary_columns, column_types)
        """
        if not parsed_logs:
            return {}, {}

        # Determine all fields
        all_fields = set()
        for log in parsed_logs:
            all_fields.update(log.keys())
            
        columns = defaultdict(list)
        column_types = {}
        
        # Determine types for each field
        for field in all_fields:
            if field == 'raw_message':
                column_types[field] = 'string'
                continue

            sample_val = next((log[field] for log in parsed_logs if field in log and log[field]), None)
            # If no non-empty sample, default to string
            if sample_val is None:
                column_types[field] = 'string'
                continue
                
            if field == 'timestamp':
                column_types[field] = 'timestamp'
            elif field == 'ip':
                column_types[field] = 'ip'
            elif sample_val.isdigit():
                column_types[field] = 'int'
            else:
                column_types[field] = 'string'

        # Populate columns
        for log in parsed_logs:
            for field in all_fields:
                val = log.get(field, '')
                ctype = column_types[field]
                
                if ctype == 'timestamp':
                    columns[field].append(self._parse_timestamp(val))
                elif ctype == 'ip':
                    columns[field].append(self._parse_ip(val))
                elif ctype == 'int':
                    try:
                        columns[field].append(int(val) if val else 0)
                    except:
                        columns[field].append(0)
                else: # string
                    columns[field].append(self._get_dict_id(field, val))
            
        # Encode Columns to Binary
        binary_columns = {}
        
        # Helper: Delta Encoder
        def encode_deltas(values: List[int]) -> bytes:
            if not values: return b''
            deltas = []
            prev = 0
            for v in values:
                diff = v - prev
                # ZigZag encoding
                encoded = (diff << 1) ^ (diff >> 63)
                deltas.append(encoded)
                prev = v
            
            # Varint pack
            out = bytearray()
            for d in deltas:
                while d >= 0x80:
                    out.append((d & 0x7F) | 0x80)
                    d >>= 7
                out.append(d)
            return bytes(out)
            
        # Helper: Dict ID Encoder (Varint)
        def encode_ids(values: List[int]) -> bytes:
            out = bytearray()
            for v in values:
                while v >= 0x80:
                    out.append((v & 0x7F) | 0x80)
                    v >>= 7
                out.append(v)
            return bytes(out)

        for field, values in columns.items():
            ctype = column_types[field]
            if ctype in ('timestamp', 'ip', 'int'):
                binary_columns[field] = encode_deltas(values)
            else:
                binary_columns[field] = encode_ids(values)
        
        return binary_columns, column_types

class UltraLogCompressor:
    """Main compressor class."""
    
    MAGIC = b'ULC1'
    
    def __init__(self):
        self.parser = LogParser()
        self.transformer = ColumnarTransformer()
        
    def compress(self, logs: List[str]) -> bytes:
        # 1. Parse
        parsed_results = [self.parser.parse_line(line) for line in logs]
        parsed = [p[0] for p in parsed_results if p[0]] # Filter failed parses
        formats = [p[1] for p in parsed_results if p[0]]
        
        if not parsed:
            print("Warning: No lines parsed successfully.")
            return b''
            
        # Determine dominant format
        dominant_format = Counter(formats).most_common(1)[0][0]
            
        # 2. Transform
        columns, col_types = self.transformer.transform(parsed)
        
        # 3. Serialize Structure
        stored_dicts = {}
        for field, d in self.transformer.dictionaries.items():
            sorted_keys = sorted(d.keys(), key=lambda k: d[k])
            stored_dicts[field] = sorted_keys
            
        structure = {
            'dicts': stored_dicts,
            'col_types': col_types,
            'count': len(parsed),
            'format': dominant_format
        }
        
        # 4. Pack Data
        data_to_compress = {
            'header': structure,
            'columns': columns
        }
        
        raw_data = pickle.dumps(data_to_compress)
        
        # 5. Compress with LZMA
        compressed = lzma.compress(raw_data, preset=9 | lzma.PRESET_EXTREME)
        
        return self.MAGIC + compressed

    def decompress(self, data: bytes) -> List[str]:
        if not data.startswith(self.MAGIC):
            raise ValueError("Invalid Magic")
            
        compressed = data[len(self.MAGIC):]
        raw_data = lzma.decompress(compressed)
        container = pickle.loads(raw_data)
        
        header = container['header']
        columns = container['columns']
        dicts = header['dicts']
        count = header['count']
        col_types = header.get('col_types', {}) # Backwards compatibility
        fmt = header.get('format', 'unknown')
        
        # Decode Columns
        def decode_varints(data: bytes) -> List[int]:
            res = []
            idx = 0
            length = len(data)
            while idx < length:
                val = 0
                shift = 0
                while True:
                    b = data[idx]
                    idx += 1
                    val |= (b & 0x7F) << shift
                    if not (b & 0x80):
                        break
                    shift += 7
                res.append(val)
            return res
            
        def decode_deltas(data: bytes) -> List[int]:
            varints = decode_varints(data)
            res = []
            prev = 0
            for v in varints:
                # ZigZag decode
                # (v >> 1) ^ -(v & 1)
                diff = (v >> 1) ^ -(v & 1)
                val = prev + diff
                res.append(val)
                prev = val
            return res
            
        # Decode all columns dynamically
        decoded_cols = {}
        for field, binary_data in columns.items():
            ctype = col_types.get(field, 'string')
            if ctype in ('timestamp', 'ip', 'int'):
                decoded_cols[field] = decode_deltas(binary_data)
            else:
                decoded_cols[field] = decode_varints(binary_data)
        
        # Reconstruct Lines
        lines = []
        
        for i in range(count):
            row = {}
            for field, col_data in decoded_cols.items():
                val_idx = col_data[i]
                ctype = col_types.get(field, 'string')
                
                if ctype == 'timestamp':
                    # Microseconds to datetime
                    ts_micros = val_idx
                    # Use utcfromtimestamp to match the UTC assumption in compress
                    dt = datetime.utcfromtimestamp(ts_micros / 1000000.0)
                    
                    if fmt == 'apache':
                        row[field] = dt.strftime("%d/%b/%Y:%H:%M:%S +0000")
                    elif fmt == 'generic':
                         row[field] = dt.strftime("%H:%M:%S")
                    else:
                        # ISO-like with ms
                        row[field] = dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
                elif ctype == 'ip':
                    ip_int = val_idx
                    row[field] = "{}.{}.{}.{}".format(
                        (ip_int >> 24) & 0xFF, (ip_int >> 16) & 0xFF, (ip_int >> 8) & 0xFF, ip_int & 0xFF
                    )
                elif ctype == 'int':
                    row[field] = str(val_idx)
                else: # string
                    row[field] = dicts[field][val_idx]

            if 'raw_message' in row:
                lines.append(row['raw_message'])
            elif fmt == 'apache':
                # 127.0.0.1 - - [01/Jan/2024:10:00:00 +0000] "GET /path HTTP/1.1" 200 1234 "ref" "ua"
                line = '{} - - [{}] "{} {} HTTP/1.1" {} {} "{}" "{}"'.format(
                    row.get('ip', '-'), 
                    row.get('timestamp', '-'), 
                    row.get('method', '-'), 
                    row.get('path', '-'), 
                    row.get('status', '-'), 
                    row.get('size', '-'), 
                    row.get('referer', '-'), 
                    row.get('useragent', '-')
                )
                lines.append(line)
            elif fmt == 'generic':
                # [08:00:01] AUTH INFO: User 1024 successfully logged in
                line = "[{}] {} {}: {}".format(
                    row.get('timestamp', ''),
                    row.get('service', ''),
                    row.get('level', ''),
                    row.get('message', '')
                )
                lines.append(line)
            elif fmt == 'logfmt':
                # 2025-02-01T... INFO service msg... key=value
                base = "{} {} {} {}".format(
                    row.get('timestamp', ''),
                    row.get('level', ''),
                    row.get('service', ''),
                    row.get('message', '')
                )
                # Extra KV pairs - Skip defaults!
                extras = []
                for k, v in row.items():
                    if k not in logfmt_fields:
                        # Heuristic: Skip empty/zero values for sparse fields
                        if v == '0' or v == '' or v == '0.0.0.0':
                            continue
                        extras.append("{}={}".format(k, v))
                
                if extras:
                    base += " " + " ".join(extras)
                lines.append(base)
            else:
                # JSON or unknown structured
                # Clean up defaults for JSON
                clean_row = {}
                for k, v in row.items():
                     if v == '0' or v == '' or v == '0.0.0.0':
                        continue
                     clean_row[k] = v
                lines.append(json.dumps(clean_row))

        return lines

    def save_to_file(self, logs: List[str], output_path: str) -> Tuple[int, int, float]:
        """Compress logs and save to file. Returns (orig_size, comp_size, time)."""
        import time
        import os
        
        start_time = time.time()
        compressed_data = self.compress(logs)
        end_time = time.time()
        
        with open(output_path, 'wb') as f:
            f.write(compressed_data)
            
        orig_size = sum(len(line.encode('utf-8')) for line in logs) # Approx
        comp_size = len(compressed_data)
        
        return orig_size, comp_size, end_time - start_time

    def load_from_file(self, input_path: str) -> Tuple[List[str], float]:
        """Load compressed logs from file. Returns (logs, time)."""
        import time
        
        with open(input_path, 'rb') as f:
            data = f.read()
            
        start_time = time.time()
        logs = self.decompress(data)
        end_time = time.time()
        
        return logs, end_time - start_time
