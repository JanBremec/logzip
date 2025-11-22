"""
LogZip Parser - Log Format Detection and Field Extraction

Detects log formats and extracts structured fields for optimized compression.
"""

import re
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from collections import Counter


class LogFormat:
    """Log format definitions."""
    
    # Apache Combined Log Format
    APACHE_COMBINED = re.compile(
        r'^(?P<ip>[\d\.]+) '
        r'(?P<ident>\S+) '
        r'(?P<user>\S+) '
        r'\[(?P<timestamp>[^\]]+)\] '
        r'"(?P<request>[^"]*)" '
        r'(?P<status>\d+) '
        r'(?P<size>\S+) '
        r'"(?P<referer>[^"]*)" '
        r'"(?P<useragent>[^"]*)"'
    )
    
    # Nginx Access Log
    NGINX_ACCESS = re.compile(
        r'^(?P<ip>[\d\.]+) '
        r'- (?P<user>\S+) '
        r'\[(?P<timestamp>[^\]]+)\] '
        r'"(?P<request>[^"]*)" '
        r'(?P<status>\d+) '
        r'(?P<size>\d+) '
        r'"(?P<referer>[^"]*)" '
        r'"(?P<useragent>[^"]*)"'
    )
    
    # Syslog Format
    SYSLOG = re.compile(
        r'^(?P<timestamp>\w+\s+\d+\s+[\d:]+) '
        r'(?P<host>\S+) '
        r'(?P<process>\S+?)(\[(?P<pid>\d+)\])?: '
        r'(?P<message>.+)$'
    )
    
    # JSON Log (common in microservices)
    JSON_LOG = re.compile(r'^\s*\{.*\}\s*$')
    
    # Generic timestamp patterns
    TIMESTAMP_PATTERNS = [
        # ISO 8601
        re.compile(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}'),
        # Apache/Nginx
        re.compile(r'\d{2}/\w+/\d{4}:\d{2}:\d{2}:\d{2}'),
        # Syslog
        re.compile(r'\w+\s+\d+\s+\d{2}:\d{2}:\d{2}'),
        # Common log timestamp
        re.compile(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}'),
    ]


class PatternDictionary:
    """Builds and manages a dictionary of common patterns."""
    
    def __init__(self, min_frequency=3):
        self.min_frequency = min_frequency
        self.patterns = {}
        self.pattern_counts = Counter()
        self.next_id = 1
    
    def learn(self, lines: List[str]):
        """Learn common patterns from log lines."""
        # Extract common substrings
        for line in lines:
            # Extract quoted strings
            quoted = re.findall(r'"([^"]+)"', line)
            for q in quoted:
                if len(q) > 10:  # Only track longer strings
                    self.pattern_counts[q] += 1
            
            # Extract HTTP status codes
            statuses = re.findall(r'\b(200|201|204|301|302|304|400|401|403|404|500|502|503)\b', line)
            for s in statuses:
                self.pattern_counts[s] += 1
            
            # Extract HTTP methods
            methods = re.findall(r'\b(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\b', line)
            for m in methods:
                self.pattern_counts[m] += 1
            
            # Extract common paths
            paths = re.findall(r'(/[\w/\-\.]+)', line)
            for p in paths:
                if len(p) > 5:
                    self.pattern_counts[p] += 1
        
        # Build dictionary from frequent patterns
        for pattern, count in self.pattern_counts.items():
            if count >= self.min_frequency:
                self.patterns[pattern] = self.next_id
                self.next_id += 1
    
    def encode(self, text: str) -> str:
        """Replace patterns with dictionary IDs."""
        result = text
        for pattern, pattern_id in sorted(self.patterns.items(), key=lambda x: len(x[0]), reverse=True):
            # Use a marker that won't appear in logs
            marker = "\x01{}\x02".format(pattern_id)
            result = result.replace(pattern, marker)
        return result
    
    def decode(self, text: str) -> str:
        """Restore patterns from dictionary IDs."""
        result = text
        id_to_pattern = {v: k for k, v in self.patterns.items()}
        for pattern_id, pattern in id_to_pattern.items():
            marker = "\x01{}\x02".format(pattern_id)
            result = result.replace(marker, pattern)
        return result
    
    def get_dictionary(self) -> Dict[int, str]:
        """Get the pattern dictionary."""
        return {v: k for k, v in self.patterns.items()}


class FieldExtractor:
    """Extracts structured fields from log lines."""
    
    def __init__(self):
        self.format_type = None
        self.pattern = None
    
    def detect_format(self, lines: List[str]) -> str:
        """Detect log format from sample lines."""
        # Try each format
        apache_matches = sum(1 for line in lines if LogFormat.APACHE_COMBINED.match(line))
        nginx_matches = sum(1 for line in lines if LogFormat.NGINX_ACCESS.match(line))
        syslog_matches = sum(1 for line in lines if LogFormat.SYSLOG.match(line))
        json_matches = sum(1 for line in lines if LogFormat.JSON_LOG.match(line))
        
        total = len(lines)
        
        # Determine format based on match percentage
        if apache_matches / total > 0.8:
            self.format_type = 'apache'
            self.pattern = LogFormat.APACHE_COMBINED
            return 'apache'
        elif nginx_matches / total > 0.8:
            self.format_type = 'nginx'
            self.pattern = LogFormat.NGINX_ACCESS
            return 'nginx'
        elif syslog_matches / total > 0.8:
            self.format_type = 'syslog'
            self.pattern = LogFormat.SYSLOG
            return 'syslog'
        elif json_matches / total > 0.8:
            self.format_type = 'json'
            return 'json'
        else:
            self.format_type = 'generic'
            return 'generic'
    
    def extract_fields(self, line: str) -> Optional[Dict[str, str]]:
        """Extract fields from a log line."""
        if self.format_type == 'json':
            import json
            try:
                return json.loads(line)
            except:
                return None
        
        if self.pattern:
            match = self.pattern.match(line)
            if match:
                return match.groupdict()
        
        # Generic extraction
        fields = {}
        
        # Try to extract timestamp
        for pattern in LogFormat.TIMESTAMP_PATTERNS:
            match = pattern.search(line)
            if match:
                fields['timestamp'] = match.group(0)
                break
        
        # Extract IP addresses
        ip_pattern = re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
        ips = ip_pattern.findall(line)
        if ips:
            fields['ip'] = ips[0]
        
        # Extract HTTP status codes
        status_pattern = re.compile(r'\b(200|201|204|301|302|304|400|401|403|404|500|502|503)\b')
        status = status_pattern.search(line)
        if status:
            fields['status'] = status.group(0)
        
        return fields if fields else None


class LogParser:
    """Main log parser with format detection and field extraction."""
    
    def __init__(self):
        self.extractor = FieldExtractor()
        self.dictionary = PatternDictionary()
        self.format_detected = False
    
    def parse_sample(self, lines: List[str]) -> str:
        """Parse sample lines to detect format and build dictionary."""
        # Detect format
        format_type = self.extractor.detect_format(lines[:100])
        self.format_detected = True
        
        # Build pattern dictionary
        self.dictionary.learn(lines[:1000])
        
        return format_type
    
    def parse_line(self, line: str) -> Dict:
        """Parse a single log line."""
        # Extract fields
        fields = self.extractor.extract_fields(line)
        
        # Encode with dictionary
        encoded_line = self.dictionary.encode(line)
        
        return {
            'original': line,
            'encoded': encoded_line,
            'fields': fields or {}
        }
    
    def parse_file(self, file_path: str) -> List[Dict]:
        """Parse entire log file."""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
        
        # Detect format if not already done
        if not self.format_detected:
            self.parse_sample(lines)
        
        # Parse all lines
        return [self.parse_line(line.rstrip('\n')) for line in lines]


class TimestampCompressor:
    """Compresses timestamps using delta encoding."""
    
    def __init__(self):
        self.base_timestamp = None
        self.last_timestamp = None
    
    def compress(self, timestamps: List[str]) -> Tuple[str, List[int]]:
        """Compress timestamps to base + deltas."""
        if not timestamps:
            return '', []
        
        # Parse first timestamp as base
        self.base_timestamp = timestamps[0]
        deltas = [0]  # First delta is always 0
        
        # Try to parse timestamps and compute deltas
        try:
            base_time = self._parse_timestamp(self.base_timestamp)
            last_time = base_time
            
            for ts in timestamps[1:]:
                current_time = self._parse_timestamp(ts)
                delta = int((current_time - last_time).total_seconds())
                deltas.append(delta)
                last_time = current_time
        except:
            # If parsing fails, store as strings
            return self.base_timestamp, [0] * len(timestamps)
        
        return self.base_timestamp, deltas
    
    def decompress(self, base: str, deltas: List[int]) -> List[str]:
        """Decompress timestamps from base + deltas."""
        if not deltas:
            return []
        
        try:
            base_time = self._parse_timestamp(base)
            timestamps = [base]
            
            current_time = base_time
            for delta in deltas[1:]:
                from datetime import timedelta
                current_time += timedelta(seconds=delta)
                timestamps.append(current_time.strftime('%Y-%m-%d %H:%M:%S'))
            
            return timestamps
        except:
            return [base] * len(deltas)
    
    def _parse_timestamp(self, ts: str) -> datetime:
        """Parse timestamp string to datetime."""
        # Try common formats
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S',
            '%d/%b/%Y:%H:%M:%S',
            '%b %d %H:%M:%S',
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(ts, fmt)
            except:
                continue
        
        raise ValueError("Unable to parse timestamp: {}".format(ts))


class IPCompressor:
    """Compresses IP addresses using range encoding."""
    
    def compress(self, ips: List[str]) -> Tuple[str, List[int]]:
        """Compress IPs to base + offsets."""
        if not ips:
            return '', []
        
        # Convert IPs to integers
        ip_ints = []
        for ip in ips:
            try:
                parts = ip.split('.')
                ip_int = (int(parts[0]) << 24) + (int(parts[1]) << 16) + \
                         (int(parts[2]) << 8) + int(parts[3])
                ip_ints.append(ip_int)
            except:
                ip_ints.append(0)
        
        # Use first IP as base
        base_ip = ips[0]
        base_int = ip_ints[0]
        
        # Compute offsets
        offsets = [ip_int - base_int for ip_int in ip_ints]
        
        return base_ip, offsets
    
    def decompress(self, base: str, offsets: List[int]) -> List[str]:
        """Decompress IPs from base + offsets."""
        if not offsets:
            return []
        
        try:
            parts = base.split('.')
            base_int = (int(parts[0]) << 24) + (int(parts[1]) << 16) + \
                       (int(parts[2]) << 8) + int(parts[3])
            
            ips = []
            for offset in offsets:
                ip_int = base_int + offset
                ip = "{}.{}.{}.{}".format(
                    (ip_int >> 24) & 0xFF,
                    (ip_int >> 16) & 0xFF,
                    (ip_int >> 8) & 0xFF,
                    ip_int & 0xFF
                )
                ips.append(ip)
            
            return ips
        except:
            return [base] * len(offsets)


if __name__ == '__main__':
    # Test with sample Apache log
    sample_logs = [
        '192.168.1.1 - - [01/Jan/2024:10:00:00 +0000] "GET /api/users HTTP/1.1" 200 1234 "-" "Mozilla/5.0"',
        '192.168.1.2 - - [01/Jan/2024:10:00:01 +0000] "GET /api/users HTTP/1.1" 200 1234 "-" "Mozilla/5.0"',
        '192.168.1.3 - - [01/Jan/2024:10:00:02 +0000] "POST /api/login HTTP/1.1" 200 567 "-" "Mozilla/5.0"',
    ]
    
    parser = LogParser()
    format_type = parser.parse_sample(sample_logs)
    print("Detected format: {}".format(format_type))
    
    # Parse lines
    for log in sample_logs:
        parsed = parser.parse_line(log)
        print("\nOriginal: {}".format(parsed['original'][:50]))
        print("Encoded:  {}".format(parsed['encoded'][:50]))
        print("Fields:   {}".format(parsed['fields']))
    
    # Test timestamp compression
    timestamps = ['2024-01-01 10:00:00', '2024-01-01 10:00:01', '2024-01-01 10:00:03']
    tc = TimestampCompressor()
    base, deltas = tc.compress(timestamps)
    print("\nTimestamp compression:")
    print("Base: {}".format(base))
    print("Deltas: {}".format(deltas))
    restored = tc.decompress(base, deltas)
    print("Restored: {}".format(restored))
    
    # Test IP compression
    ips = ['192.168.1.1', '192.168.1.2', '192.168.1.5']
    ic = IPCompressor()
    base_ip, offsets = ic.compress(ips)
    print("\nIP compression:")
    print("Base: {}".format(base_ip))
    print("Offsets: {}".format(offsets))
    restored_ips = ic.decompress(base_ip, offsets)
    print("Restored: {}".format(restored_ips))
