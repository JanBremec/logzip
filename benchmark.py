"""
TextZip Benchmark Tool

Compare TextZip compression with standard ZIP on various text types.
"""

import os
import sys
import time
import zipfile
import tempfile
from textzip_file import TextZipFile


def format_size(bytes_size):
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return "{:.2f} {}".format(bytes_size, unit)
        bytes_size /= 1024.0
    return "{:.2f} TB".format(bytes_size)


def create_test_files():
    """Create various test files for benchmarking."""
    test_files = {}
    
    # 1. Highly repetitive text
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='_repetitive.txt') as f:
        f.write("This is a test line with repeated content.\n" * 1000)
        test_files['Repetitive Text'] = f.name
    
    # 2. Source code (Python)
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='_code.py') as f:
        code = '''
def fibonacci(n):
    """Calculate Fibonacci number."""
    if n <= 1:
        return n
    return fibonacci(n-1) + fibonacci(n-2)

class Calculator:
    """Simple calculator class."""
    
    def add(self, a, b):
        return a + b
    
    def subtract(self, a, b):
        return a - b
    
    def multiply(self, a, b):
        return a * b
    
    def divide(self, a, b):
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b
'''
        f.write(code * 50)
        test_files['Source Code'] = f.name
    
    # 3. JSON data
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='_data.json') as f:
        json_data = '''
{
    "users": [
        {"id": 1, "name": "John Doe", "email": "john@example.com", "active": true},
        {"id": 2, "name": "Jane Smith", "email": "jane@example.com", "active": true},
        {"id": 3, "name": "Bob Johnson", "email": "bob@example.com", "active": false}
    ],
    "metadata": {
        "version": "1.0",
        "timestamp": "2024-01-01T00:00:00Z",
        "total_records": 3
    }
}
'''
        f.write(json_data * 100)
        test_files['JSON Data'] = f.name
    
    # 4. Log file
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='_server.log') as f:
        log_entries = [
            "[2024-01-01 10:00:00] INFO: Server started on port 8080\n",
            "[2024-01-01 10:00:01] INFO: Database connection established\n",
            "[2024-01-01 10:00:02] DEBUG: Loading configuration from config.yaml\n",
            "[2024-01-01 10:00:03] INFO: Application initialized successfully\n",
            "[2024-01-01 10:00:04] WARNING: High memory usage detected: 85%\n",
            "[2024-01-01 10:00:05] ERROR: Failed to connect to external API\n",
        ]
        for _ in range(200):
            for entry in log_entries:
                f.write(entry)
        test_files['Log File'] = f.name
    
    # 5. Natural language text
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='_prose.txt') as f:
        prose = '''
The quick brown fox jumps over the lazy dog. This pangram contains every letter 
of the alphabet at least once. It is commonly used for testing fonts and keyboards.

In the realm of text compression, various algorithms compete for supremacy. Some 
focus on speed, while others prioritize compression ratio. The best choice often 
depends on the specific use case and the nature of the data being compressed.

Burrows-Wheeler Transform is a fascinating algorithm that rearranges characters 
in a way that groups similar characters together, making subsequent compression 
steps more effective. Combined with Move-to-Front encoding and Huffman coding, 
it forms a powerful compression pipeline.
'''
        f.write(prose * 50)
        test_files['Natural Text'] = f.name
    
    return test_files


def benchmark_file(file_path, file_type):
    """Benchmark a single file."""
    tzf = TextZipFile()
    original_size = os.path.getsize(file_path)
    
    # Test TextZip
    with tempfile.NamedTemporaryFile(delete=False, suffix='.tz') as tf:
        tz_path = tf.name
    
    start_time = time.time()
    tzf.compress_file(file_path, tz_path)
    tz_compress_time = time.time() - start_time
    tz_size = os.path.getsize(tz_path)
    
    start_time = time.time()
    with tempfile.NamedTemporaryFile(delete=False) as tf:
        decomp_path = tf.name
    tzf.decompress_file(tz_path, decomp_path)
    tz_decompress_time = time.time() - start_time
    
    os.unlink(tz_path)
    os.unlink(decomp_path)
    
    # Test standard ZIP
    with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tf:
        zip_path = tf.name
    
    start_time = time.time()
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(file_path, os.path.basename(file_path))
    zip_compress_time = time.time() - start_time
    zip_size = os.path.getsize(zip_path)
    
    start_time = time.time()
    with zipfile.ZipFile(zip_path, 'r') as zf:
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            decomp_path = tf.name
        with open(decomp_path, 'wb') as f:
            f.write(zf.read(os.path.basename(file_path)))
    zip_decompress_time = time.time() - start_time
    
    os.unlink(zip_path)
    os.unlink(decomp_path)
    
    return {
        'file_type': file_type,
        'original_size': original_size,
        'tz_size': tz_size,
        'tz_compress_time': tz_compress_time,
        'tz_decompress_time': tz_decompress_time,
        'zip_size': zip_size,
        'zip_compress_time': zip_compress_time,
        'zip_decompress_time': zip_decompress_time
    }


def print_results(results):
    """Print benchmark results."""
    print("\n" + "=" * 80)
    print("TEXTZIP COMPRESSION BENCHMARK RESULTS")
    print("=" * 80)
    
    total_original = 0
    total_tz = 0
    total_zip = 0
    
    for result in results:
        print("\n{} ({}):".format(result['file_type'], format_size(result['original_size'])))
        print("-" * 80)
        
        tz_ratio = result['tz_size'] / result['original_size']
        zip_ratio = result['zip_size'] / result['original_size']
        improvement = ((result['zip_size'] - result['tz_size']) / result['zip_size'] * 100) if result['zip_size'] > 0 else 0
        
        print("  TextZip:")
        print("    Compressed size:    {}".format(format_size(result['tz_size'])))
        print("    Compression ratio:  {:.2f}%".format(tz_ratio * 100))
        print("    Space savings:      {:.2f}%".format((1 - tz_ratio) * 100))
        print("    Compression time:   {:.3f}s".format(result['tz_compress_time']))
        print("    Decompression time: {:.3f}s".format(result['tz_decompress_time']))
        
        print("\n  Standard ZIP:")
        print("    Compressed size:    {}".format(format_size(result['zip_size'])))
        print("    Compression ratio:  {:.2f}%".format(zip_ratio * 100))
        print("    Space savings:      {:.2f}%".format((1 - zip_ratio) * 100))
        print("    Compression time:   {:.3f}s".format(result['zip_compress_time']))
        print("    Decompression time: {:.3f}s".format(result['zip_decompress_time']))
        
        print("\n  Comparison:")
        if result['tz_size'] < result['zip_size']:
            print("    TextZip is {:.2f}% SMALLER than ZIP".format(improvement))
        else:
            print("    TextZip is {:.2f}% LARGER than ZIP".format(-improvement))
        
        total_original += result['original_size']
        total_tz += result['tz_size']
        total_zip += result['zip_size']
    
    # Overall statistics
    print("\n" + "=" * 80)
    print("OVERALL STATISTICS")
    print("=" * 80)
    
    overall_tz_ratio = total_tz / total_original
    overall_zip_ratio = total_zip / total_original
    overall_improvement = ((total_zip - total_tz) / total_zip * 100) if total_zip > 0 else 0
    
    print("\nTotal original size: {}".format(format_size(total_original)))
    print("\nTextZip:")
    print("  Total compressed:   {}".format(format_size(total_tz)))
    print("  Average ratio:      {:.2f}%".format(overall_tz_ratio * 100))
    print("  Average savings:    {:.2f}%".format((1 - overall_tz_ratio) * 100))
    
    print("\nStandard ZIP:")
    print("  Total compressed:   {}".format(format_size(total_zip)))
    print("  Average ratio:      {:.2f}%".format(overall_zip_ratio * 100))
    print("  Average savings:    {:.2f}%".format((1 - overall_zip_ratio) * 100))
    
    print("\nOverall Comparison:")
    if total_tz < total_zip:
        print("  TextZip is {:.2f}% SMALLER than ZIP on average".format(overall_improvement))
    else:
        print("  TextZip is {:.2f}% LARGER than ZIP on average".format(-overall_improvement))
    
    print("\n" + "=" * 80)


def main():
    """Run benchmark."""
    print("Creating test files...")
    test_files = create_test_files()
    
    print("Running benchmarks...")
    results = []
    
    for file_type, file_path in test_files.items():
        print("  Benchmarking: {}...".format(file_type))
        result = benchmark_file(file_path, file_type)
        results.append(result)
        
        # Clean up test file
        os.unlink(file_path)
    
    print_results(results)
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
