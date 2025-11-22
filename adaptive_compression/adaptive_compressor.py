"""
Adaptive Compressor - Schema-based compression using learned templates.

This module implements the compressor that uses learned templates to
efficiently encode log lines by only storing the dynamic values.
"""

import struct
import pickle
from typing import List, Dict, Tuple
from collections import defaultdict
from adaptive_compression.structure_analyzer import StructureAnalyzer, LogTemplate
from log_compression.textzip import TextCompressor, HuffmanCoding

class AdaptiveCompressor:
    """
    Compresses logs using learned structure templates.
    
    Format:
    [Header]
    - Magic: "ADPT"
    - Version: 1
    - Template Table (pickled)
    
    [Data]
    - Stream of:
      - Template ID (1 byte)
      - Encoded Values (variable)
    """
    
    MAGIC = b'ADPT'
    VERSION = 1
    
    def __init__(self):
        self.analyzer = StructureAnalyzer()
        self.templates = []  # List of LogTemplate
        self.template_map = {}  # template_str -> id
        
        # Sub-compressors for value streams
        self.huffman = HuffmanCoding()
        self.text_compressor = TextCompressor()
        
    def train(self, lines: List[str]):
        """Learn templates from sample lines."""
        self.templates = self.analyzer.learn(lines)
        self.template_map = {t.template_str: t.id for t in self.templates}
        
    def compress(self, lines: List[str]) -> bytes:
        """Compress log lines."""
        if not self.templates:
            self.train(lines[:1000])  # Auto-train if not trained
            
        # Separate values by type for better compression
        # We'll have a stream for each template's fields
        # But to keep it simple and streamable, we'll interleave or block-based?
        # Block-based is better.
        
        # For this implementation, we'll use a simple approach:
        # 1. Encode sequence of Template IDs
        # 2. For each template, collect values for each field
        # 3. Compress value streams separately
        
        template_ids = []
        template_values = defaultdict(lambda: defaultdict(list)) # template_id -> field_idx -> values
        fallback_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Match against templates
            # Optimization: The analyzer's _tokenize is slow for every line.
            # Ideally we'd have a compiled regex for each template.
            # For now, we reuse _tokenize logic which is our "matcher"
            
            template_str, field_types = self.analyzer._tokenize(line)
            
            if template_str in self.template_map:
                tid = self.template_map[template_str]
                
                # Check match first
                tmpl_parts = template_str.split()
                raw_parts = line.split()
                
                if len(tmpl_parts) != len(raw_parts):
                    # Mismatch
                    template_ids.append(0) # 0 = Fallback
                    fallback_lines.append(line)
                    continue
                
                # Match confirmed
                template_ids.append(tid)
                    
                for i, (t_part, r_part) in enumerate(zip(tmpl_parts, raw_parts)):
                    if t_part.startswith('<') and t_part.endswith('>'):
                        # It's a variable
                        template_values[tid][i].append(r_part)
                        
            else:
                template_ids.append(0) # 0 = Fallback
                fallback_lines.append(line)
        
        # Encode Template IDs
        tid_bytes = bytes(template_ids)
        # tid_compressed = self.text_compressor.compress(tid_bytes) # Caused crash
        
        # Encode Values
        value_streams = {}
        
        from log_compression.logzip_parser import TimestampCompressor, IPCompressor
        ts_comp = TimestampCompressor()
        ip_comp = IPCompressor()
        
        for tid, fields in template_values.items():
            tmpl = next(t for t in self.templates if t.id == tid)
            tmpl_parts = tmpl.template_str.split()
            
            for idx, values in fields.items():
                # Determine type
                t_part = tmpl_parts[idx]
                type_name = t_part[1:-1] # Remove < >
                
                stream_key = "{}_{}".format(tid, idx)
                
                if type_name == 'TIMESTAMP':
                    base, deltas = ts_comp.compress(values)
                    value_streams[stream_key] = pickle.dumps((base, deltas))
                elif type_name == 'IP':
                    base, offsets = ip_comp.compress(values)
                    value_streams[stream_key] = pickle.dumps((base, offsets))
                else:
                    # Generic compression for others
                    text = '\n'.join(values).encode('utf-8')
                    value_streams[stream_key] = self.text_compressor.compress(text)
        
        # Encode Fallback Lines
        fallback_data = b''
        if fallback_lines:
            fallback_text = '\n'.join(fallback_lines).encode('utf-8')
            fallback_data = self.text_compressor.compress(fallback_text)
            
        # Construct Output
        output = bytearray()
        output.extend(self.MAGIC)
        output.extend(struct.pack('B', self.VERSION))
        
        # Headers
        headers = {
            'templates': [(t.id, t.template_str) for t in self.templates],
            'value_streams': value_streams,
            'fallback': fallback_data,
            'template_ids_bytes': tid_bytes
        }
        
        header_bytes = pickle.dumps(headers)
        output.extend(struct.pack('<I', len(header_bytes)))
        output.extend(header_bytes)
        
        return bytes(output)

    def decompress(self, data: bytes) -> List[str]:
        """Decompress adaptive log data."""
        offset = 0
        if data[offset:offset+4] != self.MAGIC:
            raise ValueError("Invalid Magic")
        offset += 4
        version = data[offset]
        offset += 1
        
        header_len = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        headers = pickle.loads(data[offset:offset+header_len])
        
        # Reconstruct Templates
        templates = {tid: t_str for tid, t_str in headers['templates']}
        
        # Decompress Template IDs
        tid_bytes = headers['template_ids_bytes']
        template_ids = list(tid_bytes)
        
        # Decompress Value Streams
        value_streams = headers['value_streams']
        decoded_values = defaultdict(lambda: defaultdict(list))
        
        from log_compression.logzip_parser import TimestampCompressor, IPCompressor
        ts_comp = TimestampCompressor()
        ip_comp = IPCompressor()
        
        # Pre-decode all streams
        # This is memory intensive but simple
        for key, stream_data in value_streams.items():
            tid, idx = map(int, key.split('_'))
            # We need to know type to decode properly
            # Look up template
            tmpl_str = templates[tid]
            tmpl_parts = tmpl_str.split()
            type_name = tmpl_parts[idx][1:-1]
            
            if type_name == 'TIMESTAMP':
                base, deltas = pickle.loads(stream_data)
                values = ts_comp.decompress(base, deltas)
            elif type_name == 'IP':
                base, offsets = pickle.loads(stream_data)
                values = ip_comp.decompress(base, offsets)
            else:
                text = self.text_compressor.decompress(stream_data)
                values = text.decode('utf-8').split('\n')
            
            decoded_values[tid][idx] = values
            
        # Decompress Fallback
        fallback_lines = []
        if headers['fallback']:
            text = self.text_compressor.decompress(headers['fallback'])
            fallback_lines = text.decode('utf-8').split('\n')
        
        # Reconstruct Lines
        lines = []
        fallback_idx = 0
        
        # We need to track current index for each stream
        stream_indices = defaultdict(lambda: defaultdict(int))
        
        for tid in template_ids:
            if tid == 0:
                lines.append(fallback_lines[fallback_idx])
                fallback_idx += 1
            else:
                tmpl_str = templates[tid]
                parts = tmpl_str.split()
                line_parts = []
                
                for i, part in enumerate(parts):
                    if part.startswith('<') and part.endswith('>'):
                        # It's a variable, get next value from stream
                        val = decoded_values[tid][i][stream_indices[tid][i]]
                        stream_indices[tid][i] += 1
                        line_parts.append(val)
                    else:
                        line_parts.append(part)
                
                lines.append(' '.join(line_parts))
                
        return lines

if __name__ == '__main__':
    # Test
    from collections import defaultdict
    
    logs = [
        '192.168.1.1 - - [01/Jan/2024:10:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234',
        '192.168.1.2 - - [01/Jan/2024:10:00:01 +0000] "POST /api/login HTTP/1.1" 200 567',
        '192.168.1.1 - - [01/Jan/2024:10:00:02 +0000] "GET /index.html HTTP/1.1" 200 1234',
        'System error: disk full',
    ] * 10
    
    print("Original size: {}".format(len('\n'.join(logs))))
    
    compressor = AdaptiveCompressor()
    compressed = compressor.compress(logs)
    print("Compressed size: {}".format(len(compressed)))
    
    decompressed = compressor.decompress(compressed)
    print("Decompressed lines: {}".format(len(decompressed)))
    print("Match: {}".format(logs == decompressed))
