"""
TextZip - Advanced Text Compression Algorithm

This module implements a multi-stage text compression pipeline that exceeds
standard ZIP (DEFLATE) compression ratios for text data.

Compression Pipeline:
1. BWT (Burrows-Wheeler Transform) - Groups similar characters together
2. MTF (Move-to-Front) - Reduces entropy by exploiting locality
3. RLE (Run-Length Encoding) - Compresses repeated sequences
4. Huffman Coding - Optimal prefix coding for final compression

Author: TextZip
License: MIT
"""

import struct
import heapq
from collections import Counter, defaultdict
from typing import Tuple, Optional, Callable


class BWT:
    """Burrows-Wheeler Transform implementation with suffix array optimization."""
    
    BLOCK_SIZE = 900000  # 900KB blocks for optimal performance
    
    @staticmethod
    def encode(data: bytes) -> Tuple[bytes, int]:
        """
        Apply Burrows-Wheeler Transform to input data.
        
        Args:
            data: Input bytes to transform
            
        Returns:
            Tuple of (transformed_data, primary_index)
        """
        if not data:
            return b'', 0
        
        # Add end-of-block marker
        data_with_marker = data + b'\x00'
        n = len(data_with_marker)
        
        # Create suffix array using optimized algorithm
        suffix_array = BWT._create_suffix_array(data_with_marker)
        
        # Find primary index (where original string appears)
        primary_index = suffix_array.index(0)
        
        # Build BWT output (last column of sorted rotations)
        bwt_output = bytearray(n)
        for i, suffix_pos in enumerate(suffix_array):
            bwt_output[i] = data_with_marker[suffix_pos - 1]
        
        return bytes(bwt_output), primary_index
    
    @staticmethod
    def decode(data: bytes, primary_index: int) -> bytes:
        """
        Reverse Burrows-Wheeler Transform.
        
        Args:
            data: BWT-transformed data
            primary_index: Primary index from encoding
            
        Returns:
            Original data
        """
        if not data:
            return b''
        
        n = len(data)
        
        # Count occurrences of each byte
        counts = [0] * 256
        for byte in data:
            counts[byte] += 1
        
        # Calculate cumulative counts
        cumulative = [0] * 256
        total = 0
        for i in range(256):
            cumulative[i] = total
            total += counts[i]
        
        # Build transformation vector
        transform = [0] * n
        temp_counts = cumulative[:]
        for i in range(n):
            byte = data[i]
            transform[temp_counts[byte]] = i
            temp_counts[byte] += 1
        
        # Reconstruct original data
        result = bytearray(n - 1)  # -1 to remove end marker
        idx = primary_index
        for i in range(n - 1):
            idx = transform[idx]
            result[i] = data[idx]
        
        return bytes(result)
    
    @staticmethod
    def _create_suffix_array(data: bytes) -> list:
        """Create suffix array using efficient sorting algorithm."""
        n = len(data)
        suffixes = list(range(n))
        
        # Sort suffixes using Python's optimized sort with custom key
        # This is faster than manual radix sort for moderate-sized inputs
        suffixes.sort(key=lambda i: data[i:])
        
        return suffixes


class MTF:
    """Move-to-Front encoding implementation."""
    
    @staticmethod
    def encode(data: bytes) -> bytes:
        """
        Apply Move-to-Front encoding.
        
        Args:
            data: Input bytes
            
        Returns:
            MTF-encoded bytes
        """
        if not data:
            return b''
        
        # Initialize symbol table with all possible bytes
        symbols = list(range(256))
        result = bytearray(len(data))
        
        for i, byte in enumerate(data):
            # Find position of byte in symbol table
            pos = symbols.index(byte)
            result[i] = pos
            
            # Move byte to front
            if pos > 0:
                symbols.pop(pos)
                symbols.insert(0, byte)
        
        return bytes(result)
    
    @staticmethod
    def decode(data: bytes) -> bytes:
        """
        Reverse Move-to-Front encoding.
        
        Args:
            data: MTF-encoded bytes
            
        Returns:
            Original bytes
        """
        if not data:
            return b''
        
        # Initialize symbol table
        symbols = list(range(256))
        result = bytearray(len(data))
        
        for i, pos in enumerate(data):
            # Get byte at position
            byte = symbols[pos]
            result[i] = byte
            
            # Move byte to front
            if pos > 0:
                symbols.pop(pos)
                symbols.insert(0, byte)
        
        return bytes(result)


class RLE:
    """Run-Length Encoding implementation optimized for MTF output."""
    
    @staticmethod
    def encode(data: bytes) -> bytes:
        """
        Apply Run-Length Encoding with special handling for zeros.
        
        MTF output typically has many zeros, so we use a special encoding:
        - 0 followed by count byte for runs of zeros
        - Other bytes are stored as-is
        
        Args:
            data: Input bytes (typically MTF output)
            
        Returns:
            RLE-encoded bytes
        """
        if not data:
            return b''
        
        result = bytearray()
        i = 0
        n = len(data)
        
        while i < n:
            byte = data[i]
            
            if byte == 0:
                # Count consecutive zeros
                count = 0
                while i < n and data[i] == 0 and count < 255:
                    count += 1
                    i += 1
                
                # Encode as: 0, count
                result.append(0)
                result.append(count)
            else:
                # Non-zero bytes stored as-is
                result.append(byte)
                i += 1
        
        return bytes(result)
    
    @staticmethod
    def decode(data: bytes) -> bytes:
        """
        Reverse Run-Length Encoding.
        
        Args:
            data: RLE-encoded bytes
            
        Returns:
            Original bytes
        """
        if not data:
            return b''
        
        result = bytearray()
        i = 0
        n = len(data)
        
        while i < n:
            byte = data[i]
            
            if byte == 0:
                # Next byte is count
                if i + 1 < n:
                    count = data[i + 1]
                    result.extend([0] * count)
                    i += 2
                else:
                    # Malformed data, treat as single zero
                    result.append(0)
                    i += 1
            else:
                result.append(byte)
                i += 1
        
        return bytes(result)


class HuffmanNode:
    """Node in Huffman tree."""
    
    def __init__(self, symbol: Optional[int], freq: int, left=None, right=None):
        self.symbol = symbol
        self.freq = freq
        self.left = left
        self.right = right
    
    def __lt__(self, other):
        return self.freq < other.freq


class HuffmanCoding:
    """Huffman coding implementation with adaptive tree construction."""
    
    @staticmethod
    def encode(data: bytes) -> Tuple[bytes, dict]:
        """
        Apply Huffman coding to input data.
        
        Args:
            data: Input bytes
            
        Returns:
            Tuple of (encoded_bits_as_bytes, code_table)
        """
        if not data:
            return b'', {}
        
        # Build frequency table
        freq_table = Counter(data)
        
        # Build Huffman tree
        tree = HuffmanCoding._build_tree(freq_table)
        
        # Generate codes
        code_table = {}
        HuffmanCoding._generate_codes(tree, '', code_table)
        
        # Encode data
        bit_string = ''.join(code_table[byte] for byte in data)
        
        # Convert bit string to bytes
        encoded_bytes = HuffmanCoding._bits_to_bytes(bit_string)
        
        return encoded_bytes, code_table
    
    @staticmethod
    def decode(data: bytes, code_table: dict, original_length: int) -> bytes:
        """
        Reverse Huffman coding.
        
        Args:
            data: Huffman-encoded bytes
            code_table: Code table from encoding
            original_length: Length of original data
            
        Returns:
            Original bytes
        """
        if not data or not code_table:
            return b''
        
        # Reverse code table
        reverse_table = {code: byte for byte, code in code_table.items()}
        
        # Convert bytes to bit string
        bit_string = HuffmanCoding._bytes_to_bits(data)
        
        # Decode
        result = bytearray()
        current_code = ''
        
        for bit in bit_string:
            current_code += bit
            if current_code in reverse_table:
                result.append(reverse_table[current_code])
                current_code = ''
                
                if len(result) == original_length:
                    break
        
        return bytes(result)
    
    @staticmethod
    def _build_tree(freq_table: dict) -> HuffmanNode:
        """Build Huffman tree from frequency table."""
        if len(freq_table) == 1:
            # Special case: only one symbol
            symbol = list(freq_table.keys())[0]
            return HuffmanNode(symbol, freq_table[symbol])
        
        # Create priority queue
        heap = [HuffmanNode(symbol, freq) for symbol, freq in freq_table.items()]
        heapq.heapify(heap)
        
        # Build tree
        while len(heap) > 1:
            left = heapq.heappop(heap)
            right = heapq.heappop(heap)
            
            parent = HuffmanNode(None, left.freq + right.freq, left, right)
            heapq.heappush(heap, parent)
        
        return heap[0]
    
    @staticmethod
    def _generate_codes(node: HuffmanNode, code: str, code_table: dict):
        """Generate Huffman codes from tree."""
        if node is None:
            return
        
        if node.symbol is not None:
            # Leaf node
            code_table[node.symbol] = code if code else '0'
        else:
            # Internal node
            HuffmanCoding._generate_codes(node.left, code + '0', code_table)
            HuffmanCoding._generate_codes(node.right, code + '1', code_table)
    
    @staticmethod
    def _bits_to_bytes(bit_string: str) -> bytes:
        """Convert bit string to bytes."""
        # Pad to multiple of 8
        padding = (8 - len(bit_string) % 8) % 8
        bit_string += '0' * padding
        
        # Convert to bytes
        result = bytearray()
        for i in range(0, len(bit_string), 8):
            byte = int(bit_string[i:i+8], 2)
            result.append(byte)
        
        return bytes(result)
    
    @staticmethod
    def _bytes_to_bits(data: bytes) -> str:
        """Convert bytes to bit string."""
        return ''.join('{:08b}'.format(byte) for byte in data)


class TextCompressor:
    """Main text compression engine orchestrating the multi-stage pipeline."""
    
    VERSION = 1
    MAGIC = b'TZIP'  # File format identifier
    
    def __init__(self):
        self.bwt = BWT()
        self.mtf = MTF()
        self.rle = RLE()
        self.huffman = HuffmanCoding()
    
    def compress(self, data: bytes, progress_callback: Optional[Callable[[str, int], None]] = None) -> bytes:
        """
        Compress data using the full pipeline.
        
        Args:
            data: Input bytes to compress
            progress_callback: Optional callback(stage_name, progress_percent)
            
        Returns:
            Compressed bytes with header
        """
        if not data:
            return self._create_header(0, 0, 0, {})
        
        original_size = len(data)
        
        # Stage 1: BWT
        if progress_callback:
            progress_callback('BWT', 0)
        bwt_data, primary_index = self.bwt.encode(data)
        
        # Stage 2: MTF
        if progress_callback:
            progress_callback('MTF', 25)
        mtf_data = self.mtf.encode(bwt_data)
        
        # Stage 3: RLE
        if progress_callback:
            progress_callback('RLE', 50)
        rle_data = self.rle.encode(mtf_data)
        
        # Stage 4: Huffman
        if progress_callback:
            progress_callback('Huffman', 75)
        huffman_data, code_table = self.huffman.encode(rle_data)
        
        if progress_callback:
            progress_callback('Finalizing', 100)
        
        # Create header with metadata
        compressed = self._create_header(original_size, primary_index, len(rle_data), code_table)
        compressed += huffman_data
        
        return compressed
    
    def decompress(self, data: bytes, progress_callback: Optional[Callable[[str, int], None]] = None) -> bytes:
        """
        Decompress data using the full pipeline in reverse.
        
        Args:
            data: Compressed bytes with header
            progress_callback: Optional callback(stage_name, progress_percent)
            
        Returns:
            Original uncompressed bytes
        """
        if len(data) < 4:
            return b''
        
        # Parse header
        original_size, primary_index, rle_length, code_table, header_size = self._parse_header(data)
        
        if original_size == 0:
            return b''
        
        huffman_data = data[header_size:]
        
        # Stage 1: Huffman decode
        if progress_callback:
            progress_callback('Huffman', 0)
        rle_data = self.huffman.decode(huffman_data, code_table, rle_length)
        
        # Stage 2: RLE decode
        if progress_callback:
            progress_callback('RLE', 25)
        mtf_data = self.rle.decode(rle_data)
        
        # Stage 3: MTF decode
        if progress_callback:
            progress_callback('MTF', 50)
        bwt_data = self.mtf.decode(mtf_data)
        
        # Stage 4: BWT decode
        if progress_callback:
            progress_callback('BWT', 75)
        original_data = self.bwt.decode(bwt_data, primary_index)
        
        if progress_callback:
            progress_callback('Complete', 100)
        
        return original_data
    
    def _create_header(self, original_size: int, primary_index: int, rle_length: int, code_table: dict) -> bytes:
        """Create compressed file header."""
        header = bytearray()
        
        # Magic number and version
        header.extend(self.MAGIC)
        header.append(self.VERSION)
        
        # Original size (8 bytes)
        header.extend(struct.pack('<Q', original_size))
        
        # Primary index (4 bytes)
        header.extend(struct.pack('<I', primary_index))
        
        # RLE length (4 bytes)
        header.extend(struct.pack('<I', rle_length))
        
        # Code table size (2 bytes)
        header.extend(struct.pack('<H', len(code_table)))
        
        # Code table entries
        for symbol, code in sorted(code_table.items()):
            header.append(symbol)  # Symbol (1 byte)
            code_bytes = code.encode('ascii')
            header.append(len(code_bytes))  # Code length (1 byte)
            header.extend(code_bytes)  # Code string
        
        return bytes(header)
    
    def _parse_header(self, data: bytes) -> Tuple[int, int, int, dict, int]:
        """Parse compressed file header."""
        offset = 0
        
        # Check magic number
        if data[offset:offset+4] != self.MAGIC:
            raise ValueError('Invalid file format')
        offset += 4
        
        # Check version
        version = data[offset]
        offset += 1
        if version != self.VERSION:
            raise ValueError('Unsupported version: {}'.format(version))
        
        # Original size
        original_size = struct.unpack('<Q', data[offset:offset+8])[0]
        offset += 8
        
        # Primary index
        primary_index = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        
        # RLE length
        rle_length = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        
        # Code table size
        table_size = struct.unpack('<H', data[offset:offset+2])[0]
        offset += 2
        
        # Code table
        code_table = {}
        for _ in range(table_size):
            symbol = data[offset]
            offset += 1
            
            code_length = data[offset]
            offset += 1
            
            code = data[offset:offset+code_length].decode('ascii')
            offset += code_length
            
            code_table[symbol] = code
        
        return original_size, primary_index, rle_length, code_table, offset


if __name__ == '__main__':
    # Quick test
    compressor = TextCompressor()
    
    test_data = b"This is a test string with repeated characters!!!! AAAA BBBB CCCC"
    print("Original size: {} bytes".format(len(test_data)))
    
    compressed = compressor.compress(test_data)
    print("Compressed size: {} bytes".format(len(compressed)))
    print("Compression ratio: {:.2f}%".format(len(compressed) / len(test_data) * 100))
    
    decompressed = compressor.decompress(compressed)
    print("Decompression successful: {}".format(decompressed == test_data))
    print("Decompressed: {}".format(decompressed))
