"""
TextZip Test Suite

Comprehensive tests for the TextZip compression algorithm.
"""

import unittest
import os
import tempfile
from textzip import TextCompressor, BWT, MTF, RLE, HuffmanCoding


class TestBWT(unittest.TestCase):
    """Test Burrows-Wheeler Transform."""
    
    def test_simple_encode_decode(self):
        """Test basic BWT encoding and decoding."""
        data = b"banana"
        encoded, primary_index = BWT.encode(data)
        decoded = BWT.decode(encoded, primary_index)
        self.assertEqual(data, decoded)
    
    def test_empty_data(self):
        """Test BWT with empty data."""
        data = b""
        encoded, primary_index = BWT.encode(data)
        decoded = BWT.decode(encoded, primary_index)
        self.assertEqual(data, decoded)
    
    def test_single_character(self):
        """Test BWT with single character."""
        data = b"a"
        encoded, primary_index = BWT.encode(data)
        decoded = BWT.decode(encoded, primary_index)
        self.assertEqual(data, decoded)
    
    def test_repeated_characters(self):
        """Test BWT with repeated characters."""
        data = b"aaaaaabbbbbbcccccc"
        encoded, primary_index = BWT.encode(data)
        decoded = BWT.decode(encoded, primary_index)
        self.assertEqual(data, decoded)
    
    def test_long_text(self):
        """Test BWT with longer text."""
        data = b"The quick brown fox jumps over the lazy dog" * 10
        encoded, primary_index = BWT.encode(data)
        decoded = BWT.decode(encoded, primary_index)
        self.assertEqual(data, decoded)


class TestMTF(unittest.TestCase):
    """Test Move-to-Front encoding."""
    
    def test_simple_encode_decode(self):
        """Test basic MTF encoding and decoding."""
        data = b"banana"
        encoded = MTF.encode(data)
        decoded = MTF.decode(encoded)
        self.assertEqual(data, decoded)
    
    def test_empty_data(self):
        """Test MTF with empty data."""
        data = b""
        encoded = MTF.encode(data)
        decoded = MTF.decode(encoded)
        self.assertEqual(data, decoded)
    
    def test_repeated_characters(self):
        """Test MTF with repeated characters (should produce many zeros)."""
        data = b"aaaaaabbbbbbcccccc"
        encoded = MTF.encode(data)
        # After first 'a', subsequent 'a's should be at position 0
        self.assertTrue(encoded.count(0) > 0)
        decoded = MTF.decode(encoded)
        self.assertEqual(data, decoded)


class TestRLE(unittest.TestCase):
    """Test Run-Length Encoding."""
    
    def test_simple_encode_decode(self):
        """Test basic RLE encoding and decoding."""
        data = b"\x00\x00\x00\x00\x01\x02\x00\x00"
        encoded = RLE.encode(data)
        decoded = RLE.decode(encoded)
        self.assertEqual(data, decoded)
    
    def test_empty_data(self):
        """Test RLE with empty data."""
        data = b""
        encoded = RLE.encode(data)
        decoded = RLE.decode(encoded)
        self.assertEqual(data, decoded)
    
    def test_no_zeros(self):
        """Test RLE with no zeros."""
        data = b"\x01\x02\x03\x04\x05"
        encoded = RLE.encode(data)
        decoded = RLE.decode(encoded)
        self.assertEqual(data, decoded)
    
    def test_many_zeros(self):
        """Test RLE with many consecutive zeros."""
        data = b"\x00" * 100
        encoded = RLE.encode(data)
        # Should be much shorter
        self.assertLess(len(encoded), len(data))
        decoded = RLE.decode(encoded)
        self.assertEqual(data, decoded)


class TestHuffmanCoding(unittest.TestCase):
    """Test Huffman coding."""
    
    def test_simple_encode_decode(self):
        """Test basic Huffman encoding and decoding."""
        data = b"hello world"
        encoded, code_table = HuffmanCoding.encode(data)
        decoded = HuffmanCoding.decode(encoded, code_table, len(data))
        self.assertEqual(data, decoded)
    
    def test_empty_data(self):
        """Test Huffman with empty data."""
        data = b""
        encoded, code_table = HuffmanCoding.encode(data)
        self.assertEqual(encoded, b"")
        self.assertEqual(code_table, {})
    
    def test_single_character(self):
        """Test Huffman with single unique character."""
        data = b"aaaa"
        encoded, code_table = HuffmanCoding.encode(data)
        decoded = HuffmanCoding.decode(encoded, code_table, len(data))
        self.assertEqual(data, decoded)
    
    def test_varied_frequencies(self):
        """Test Huffman with varied character frequencies."""
        data = b"aaaaaabbbbccde"
        encoded, code_table = HuffmanCoding.encode(data)
        decoded = HuffmanCoding.decode(encoded, code_table, len(data))
        self.assertEqual(data, decoded)


class TestTextCompressor(unittest.TestCase):
    """Test the full compression pipeline."""
    
    def test_simple_compression(self):
        """Test basic compression and decompression."""
        compressor = TextCompressor()
        data = b"This is a test string with some repeated text. " * 10
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
    
    def test_empty_data(self):
        """Test compression of empty data."""
        compressor = TextCompressor()
        data = b""
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
    
    def test_small_data(self):
        """Test compression of small data."""
        compressor = TextCompressor()
        data = b"Hello"
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
    
    def test_highly_repetitive(self):
        """Test compression of highly repetitive data."""
        compressor = TextCompressor()
        data = b"AAAA BBBB CCCC DDDD " * 100
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
        # Should achieve good compression
        ratio = len(compressed) / len(data)
        self.assertLess(ratio, 0.5)  # At least 50% compression
    
    def test_code_like_text(self):
        """Test compression of code-like text."""
        compressor = TextCompressor()
        data = b'''
def hello_world():
    print("Hello, World!")
    for i in range(10):
        print(i)
''' * 20
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
    
    def test_json_like_text(self):
        """Test compression of JSON-like text."""
        compressor = TextCompressor()
        data = b'''{"name": "John", "age": 30, "city": "New York"}''' * 50
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
    
    def test_binary_data(self):
        """Test compression of binary data."""
        compressor = TextCompressor()
        data = bytes(range(256)) * 10
        
        compressed = compressor.compress(data)
        decompressed = compressor.decompress(compressed)
        
        self.assertEqual(data, decompressed)
    
    def test_compression_ratio(self):
        """Test that compression achieves reasonable ratios on text."""
        compressor = TextCompressor()
        
        # Highly compressible text
        data = b"This is a test. " * 1000
        compressed = compressor.compress(data)
        ratio = len(compressed) / len(data)
        
        # Should achieve very good compression on repetitive text
        self.assertLess(ratio, 0.2)  # At least 80% compression
    
    def test_progress_callback(self):
        """Test that progress callback is called."""
        compressor = TextCompressor()
        data = b"Test data " * 100
        
        stages = []
        
        def callback(stage, percent):
            stages.append((stage, percent))
        
        compressed = compressor.compress(data, callback)
        
        # Should have called callback multiple times
        self.assertGreater(len(stages), 0)
        
        # Should have called with different stages
        stage_names = [s[0] for s in stages]
        self.assertIn('BWT', stage_names)
        self.assertIn('MTF', stage_names)
        self.assertIn('RLE', stage_names)
        self.assertIn('Huffman', stage_names)


class TestFileOperations(unittest.TestCase):
    """Test file compression and decompression."""
    
    def setUp(self):
        """Create temporary test file."""
        self.test_file = tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt')
        self.test_file.write("This is a test file with repeated content. " * 100)
        self.test_file.close()
    
    def tearDown(self):
        """Clean up temporary files."""
        try:
            os.unlink(self.test_file.name)
        except:
            pass
        
        # Clean up any .tz files
        tz_file = self.test_file.name + '.tz'
        if os.path.exists(tz_file):
            os.unlink(tz_file)
    
    def test_file_compression(self):
        """Test file compression and decompression."""
        from textzip_file import TextZipFile
        
        tzf = TextZipFile()
        
        # Compress
        compressed_path = tzf.compress_file(self.test_file.name)
        self.assertTrue(os.path.exists(compressed_path))
        
        # Decompress
        decompressed_path = self.test_file.name + '.decompressed'
        tzf.decompress_file(compressed_path, decompressed_path)
        self.assertTrue(os.path.exists(decompressed_path))
        
        # Verify
        with open(self.test_file.name, 'rb') as f1, open(decompressed_path, 'rb') as f2:
            self.assertEqual(f1.read(), f2.read())
        
        # Clean up
        os.unlink(decompressed_path)


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(__import__(__name__))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    import sys
    sys.exit(run_tests())
