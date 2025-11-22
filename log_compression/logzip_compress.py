"""
LogZip Compression Engine - Optimized Log Compression

Combines log-specific preprocessing with multi-stage compression pipeline.
"""

import struct
import pickle
from typing import List, Dict, Tuple, Optional
from .logzip_parser import LogParser, TimestampCompressor, IPCompressor, PatternDictionary
from .textzip import BWT, MTF, RLE, HuffmanCoding


class LogZipCompressor:
    """Main compression engine optimized for server logs."""
    
    VERSION = 1
    MAGIC = b'LZIP'
    
    def __init__(self):
        self.parser = LogParser()
        self.timestamp_compressor = TimestampCompressor()
        self.ip_compressor = IPCompressor()
        
        # Core compression stages
        self.bwt = BWT()
        self.mtf = MTF()
        self.rle = RLE()
        self.huffman = HuffmanCoding()
    
    def compress_logs(self, lines: List[str]) -> bytes:
        """
        Compress log lines using log-specific optimizations.
        
        Args:
            lines: List of log lines
            
        Returns:
            Compressed bytes with header
        """
        if not lines:
            return self._create_header({}, '', [], '', [], b'')
        
        # Step 1: Parse and detect format
        format_type = self.parser.parse_sample(lines)
        
        # Step 2: Extract fields from all lines
        parsed_lines = [self.parser.parse_line(line) for line in lines]
        
        # Step 3: Separate fields for specialized compression
        timestamps = []
        ips = []
        status_codes = []
        messages = []
        
        for parsed in parsed_lines:
            fields = parsed['fields']
            timestamps.append(fields.get('timestamp', ''))
            ips.append(fields.get('ip', ''))
            status_codes.append(fields.get('status', ''))
            messages.append(parsed['encoded'])
        
        # Step 4: Compress each field type separately
        
        # Timestamps: delta encoding
        ts_base, ts_deltas = self.timestamp_compressor.compress(
            [ts for ts in timestamps if ts]
        )
        ts_deltas_bytes = self._encode_deltas(ts_deltas)
        
        # IPs: range encoding
        ip_base, ip_offsets = self.ip_compressor.compress(
            [ip for ip in ips if ip]
        )
        ip_offsets_bytes = self._encode_deltas(ip_offsets)
        
        # Status codes: simple dictionary
        status_dict = self._build_status_dict(status_codes)
        status_encoded = self._encode_statuses(status_codes, status_dict)
        
        # Messages: full compression pipeline
        messages_text = '\n'.join(messages).encode('utf-8', errors='ignore')
        
        # Apply BWT + MTF + RLE + Huffman to messages
        bwt_data, primary_index = self.bwt.encode(messages_text)
        mtf_data = self.mtf.encode(bwt_data)
        rle_data = self.rle.encode(mtf_data)
        huffman_data, code_table = self.huffman.encode(rle_data)
        
        # Step 5: Create compressed output
        metadata = {
            'format': format_type,
            'num_lines': len(lines),
            'pattern_dict': self.parser.dictionary.get_dictionary(),
            'status_dict': status_dict,
            'primary_index': primary_index,
            'rle_length': len(rle_data),
            'code_table': code_table
        }
        
        compressed = self._create_header(
            metadata,
            ts_base,
            ts_deltas_bytes,
            ip_base,
            ip_offsets_bytes,
            status_encoded
        )
        compressed += huffman_data
        
        return compressed
    
    def decompress_logs(self, data: bytes) -> List[str]:
        """
        Decompress log data.
        
        Args:
            data: Compressed bytes
            
        Returns:
            List of original log lines
        """
        # Parse header
        (metadata, ts_base, ts_deltas_bytes, ip_base, 
         ip_offsets_bytes, status_encoded, header_size) = self._parse_header(data)
        
        if metadata['num_lines'] == 0:
            return []
        
        # Restore pattern dictionary
        self.parser.dictionary.patterns = {
            v: k for k, v in metadata['pattern_dict'].items()
        }
        
        # Decompress messages
        huffman_data = data[header_size:]
        rle_data = self.huffman.decode(
            huffman_data,
            metadata['code_table'],
            metadata['rle_length']
        )
        mtf_data = self.rle.decode(rle_data)
        bwt_data = self.mtf.decode(mtf_data)
        messages_text = self.bwt.decode(bwt_data, metadata['primary_index'])
        
        messages = messages_text.decode('utf-8', errors='ignore').split('\n')
        
        # Decompress timestamps
        ts_deltas = self._decode_deltas(ts_deltas_bytes)
        timestamps = self.timestamp_compressor.decompress(ts_base, ts_deltas)
        
        # Decompress IPs
        ip_offsets = self._decode_deltas(ip_offsets_bytes)
        ips = self.ip_compressor.decompress(ip_base, ip_offsets)
        
        # Decompress status codes
        status_codes = self._decode_statuses(status_encoded, metadata['status_dict'])
        
        # Reconstruct log lines
        lines = []
        for i, message in enumerate(messages):
            # Decode pattern dictionary
            decoded = self.parser.dictionary.decode(message)
            lines.append(decoded)
        
        return lines
    
    def _build_status_dict(self, status_codes: List[str]) -> Dict[str, int]:
        """Build dictionary for status codes."""
        unique_statuses = list(set(s for s in status_codes if s))
        return {status: idx for idx, status in enumerate(unique_statuses)}
    
    def _encode_statuses(self, status_codes: List[str], status_dict: Dict[str, int]) -> bytes:
        """Encode status codes using dictionary."""
        encoded = bytearray()
        for status in status_codes:
            if status in status_dict:
                encoded.append(status_dict[status])
            else:
                encoded.append(255)  # Unknown status
        return bytes(encoded)
    
    def _decode_statuses(self, encoded: bytes, status_dict: Dict[str, int]) -> List[str]:
        """Decode status codes from dictionary."""
        reverse_dict = {v: k for k, v in status_dict.items()}
        return [reverse_dict.get(b, '') for b in encoded]
    
    def _encode_deltas(self, deltas: List[int]) -> bytes:
        """Encode list of deltas as bytes."""
        # Use variable-length encoding for efficiency
        encoded = bytearray()
        for delta in deltas:
            # Handle negative deltas
            if delta < 0:
                delta = (-delta << 1) | 1
            else:
                delta = delta << 1
            
            # Variable-length encoding
            while delta > 127:
                encoded.append((delta & 0x7F) | 0x80)
                delta >>= 7
            encoded.append(delta & 0x7F)
        
        return bytes(encoded)
    
    def _decode_deltas(self, data: bytes) -> List[int]:
        """Decode deltas from bytes."""
        deltas = []
        i = 0
        
        while i < len(data):
            delta = 0
            shift = 0
            
            while i < len(data):
                byte = data[i]
                i += 1
                delta |= (byte & 0x7F) << shift
                if not (byte & 0x80):
                    break
                shift += 7
            
            # Decode sign
            if delta & 1:
                delta = -(delta >> 1)
            else:
                delta = delta >> 1
            
            deltas.append(delta)
        
        return deltas
    
    def _create_header(self, metadata: Dict, ts_base: str, ts_deltas: bytes,
                      ip_base: str, ip_offsets: bytes, status_encoded: bytes) -> bytes:
        """Create compressed file header."""
        header = bytearray()
        
        # Magic and version
        header.extend(self.MAGIC)
        header.append(self.VERSION)
        
        # Serialize metadata with pickle
        metadata_bytes = pickle.dumps(metadata)
        header.extend(struct.pack('<I', len(metadata_bytes)))
        header.extend(metadata_bytes)
        
        # Timestamp data
        ts_base_bytes = ts_base.encode('utf-8')
        header.extend(struct.pack('<H', len(ts_base_bytes)))
        header.extend(ts_base_bytes)
        header.extend(struct.pack('<I', len(ts_deltas)))
        header.extend(ts_deltas)
        
        # IP data
        ip_base_bytes = ip_base.encode('utf-8')
        header.extend(struct.pack('<H', len(ip_base_bytes)))
        header.extend(ip_base_bytes)
        header.extend(struct.pack('<I', len(ip_offsets)))
        header.extend(ip_offsets)
        
        # Status codes
        header.extend(struct.pack('<I', len(status_encoded)))
        header.extend(status_encoded)
        
        return bytes(header)
    
    def _parse_header(self, data: bytes) -> Tuple:
        """Parse compressed file header."""
        offset = 0
        
        # Check magic
        if data[offset:offset+4] != self.MAGIC:
            raise ValueError('Invalid file format')
        offset += 4
        
        # Check version
        version = data[offset]
        offset += 1
        if version != self.VERSION:
            raise ValueError('Unsupported version: {}'.format(version))
        
        # Metadata
        metadata_len = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        metadata = pickle.loads(data[offset:offset+metadata_len])
        offset += metadata_len
        
        # Timestamp data
        ts_base_len = struct.unpack('<H', data[offset:offset+2])[0]
        offset += 2
        ts_base = data[offset:offset+ts_base_len].decode('utf-8')
        offset += ts_base_len
        
        ts_deltas_len = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        ts_deltas = data[offset:offset+ts_deltas_len]
        offset += ts_deltas_len
        
        # IP data
        ip_base_len = struct.unpack('<H', data[offset:offset+2])[0]
        offset += 2
        ip_base = data[offset:offset+ip_base_len].decode('utf-8')
        offset += ip_base_len
        
        ip_offsets_len = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        ip_offsets = data[offset:offset+ip_offsets_len]
        offset += ip_offsets_len
        
        # Status codes
        status_len = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        status_encoded = data[offset:offset+status_len]
        offset += status_len
        
        return (metadata, ts_base, ts_deltas, ip_base, 
                ip_offsets, status_encoded, offset)


if __name__ == '__main__':
    # Test with sample logs
    sample_logs = [
        '192.168.1.1 - - [01/Jan/2024:10:00:00 +0000] "GET /api/users HTTP/1.1" 200 1234 "-" "Mozilla/5.0"',
        '192.168.1.2 - - [01/Jan/2024:10:00:01 +0000] "GET /api/users HTTP/1.1" 200 1234 "-" "Mozilla/5.0"',
        '192.168.1.3 - - [01/Jan/2024:10:00:02 +0000] "POST /api/login HTTP/1.1" 200 567 "-" "Mozilla/5.0"',
        '192.168.1.1 - - [01/Jan/2024:10:00:03 +0000] "GET /api/users HTTP/1.1" 404 0 "-" "Mozilla/5.0"',
    ] * 100  # Repeat for better compression
    
    print("Testing LogZip compression...")
    print("Number of log lines: {}".format(len(sample_logs)))
    
    # Calculate original size
    original_text = '\n'.join(sample_logs)
    original_size = len(original_text.encode('utf-8'))
    print("Original size: {} bytes".format(original_size))
    
    # Compress
    compressor = LogZipCompressor()
    compressed = compressor.compress_logs(sample_logs)
    print("Compressed size: {} bytes".format(len(compressed)))
    print("Compression ratio: {:.2f}%".format(len(compressed) / original_size * 100))
    print("Space savings: {:.2f}%".format((1 - len(compressed) / original_size) * 100))
    
    # Decompress
    decompressed = compressor.decompress_logs(compressed)
    print("\nDecompression test:")
    print("Original lines: {}".format(len(sample_logs)))
    print("Decompressed lines: {}".format(len(decompressed)))
    print("Match: {}".format(sample_logs[:5] == decompressed[:5]))
    
    print("\nFirst decompressed line:")
    print(decompressed[0])
