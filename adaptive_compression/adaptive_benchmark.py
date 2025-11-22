"""
Adaptive Benchmark - Compare Adaptive vs LogZip vs gzip

Benchmarks the self-optimizing adaptive compressor.
"""

import os
import sys
import time
import gzip
import random
from adaptive_compression.adaptive_compressor import AdaptiveCompressor
from log_compression.logzip_compress import LogZipCompressor
from log_compression.log_benchmark import generate_apache_logs, format_size, print_results
from log_compression.report_generator import generate_html_report

def benchmark_adaptive(logs):
    """Benchmark Adaptive Compressor."""
    data = '\n'.join(logs).encode('utf-8')
    
    def compress(d):
        compressor = AdaptiveCompressor()
        # Train on first 1000 lines
        compressor.train(logs[:1000])
        return compressor.compress(logs)
    
    def decompress(d):
        compressor = AdaptiveCompressor()
        decompressed_logs = compressor.decompress(d)
        return '\n'.join(decompressed_logs).encode('utf-8')
    
    # Measure
    original_size = len(data)
    
    start_time = time.time()
    compressed = compress(data)
    compress_time = time.time() - start_time
    compressed_size = len(compressed)
    
    start_time = time.time()
    decompressed = decompress(compressed)
    decompress_time = time.time() - start_time
    
    success = (decompressed == data)
    
    return {
        'name': 'Adaptive',
        'original_size': original_size,
        'compressed_size': compressed_size,
        'compress_time': compress_time,
        'decompress_time': decompress_time,
        'ratio': compressed_size / original_size,
        'success': success
    }

def benchmark_logzip(logs):
    """Benchmark LogZip."""
    data = '\n'.join(logs).encode('utf-8')
    
    def compress(d):
        compressor = LogZipCompressor()
        return compressor.compress_logs(logs)
    
    def decompress(d):
        compressor = LogZipCompressor()
        decompressed_logs = compressor.decompress_logs(d)
        return '\n'.join(decompressed_logs).encode('utf-8')
    
    original_size = len(data)
    start_time = time.time()
    compressed = compress(data)
    compress_time = time.time() - start_time
    compressed_size = len(compressed)
    
    start_time = time.time()
    decompressed = decompress(compressed)
    decompress_time = time.time() - start_time
    
    return {
        'name': 'LogZip',
        'original_size': original_size,
        'compressed_size': compressed_size,
        'compress_time': compress_time,
        'decompress_time': decompress_time,
        'ratio': compressed_size / original_size,
        'success': (decompressed == data)
    }

def benchmark_gzip(logs):
    """Benchmark gzip."""
    data = '\n'.join(logs).encode('utf-8')
    
    def compress(d):
        return gzip.compress(d, compresslevel=9)
    
    def decompress(d):
        return gzip.decompress(d)
    
    original_size = len(data)
    start_time = time.time()
    compressed = compress(data)
    compress_time = time.time() - start_time
    compressed_size = len(compressed)
    
    start_time = time.time()
    decompressed = decompress(compressed)
    decompress_time = time.time() - start_time
    
    return {
        'name': 'gzip -9',
        'original_size': original_size,
        'compressed_size': compressed_size,
        'compress_time': compress_time,
        'decompress_time': decompress_time,
        'ratio': compressed_size / original_size,
        'success': (decompressed == data)
    }

def main():
    print("Adaptive Compression Benchmark")
    print("Generating 2,000 Apache log lines...")
    logs = generate_apache_logs(2000)
    
    results = []
    
    print("\nTesting Adaptive Compressor...")
    results.append(benchmark_adaptive(logs))
    
    print("Testing LogZip...")
    results.append(benchmark_logzip(logs))
    
    print("Testing gzip...")
    results.append(benchmark_gzip(logs))
    
    print_results("Adaptive vs LogZip vs gzip", results)
    
    generate_html_report(results, "adaptive_benchmark_report.html")

if __name__ == '__main__':
    main()
