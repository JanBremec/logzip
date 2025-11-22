"""
LogZip Benchmark - Compare with gzip, bzip2, xz

Comprehensive benchmarking against standard compression tools.
"""

import os
import sys
import time
import gzip
import bz2
import tempfile
import subprocess
try:
    from .logzip_compress import LogZipCompressor
except SystemError:
    from logzip_compress import LogZipCompressor


def format_size(bytes_size):
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return "{:.2f} {}".format(bytes_size, unit)
        bytes_size /= 1024.0
    return "{:.2f} TB".format(bytes_size)


def generate_apache_logs(num_lines=10000):
    """Generate realistic Apache access logs."""
    import random
    
    ips = ['192.168.1.{}'.format(i) for i in range(1, 50)]
    methods = ['GET', 'POST', 'PUT', 'DELETE']
    paths = ['/api/users', '/api/login', '/api/products', '/api/orders', '/']
    statuses = ['200', '201', '400', '404', '500']
    user_agents = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
    ]
    
    logs = []
    base_time = '01/Jan/2024:10:00:00'
    
    for i in range(num_lines):
        ip = random.choice(ips)
        method = random.choice(methods)
        path = random.choice(paths)
        status = random.choice(statuses)
        size = random.randint(100, 5000)
        user_agent = random.choice(user_agents)
        
        # Increment timestamp
        minutes = i // 60
        seconds = i % 60
        timestamp = '01/Jan/2024:10:{:02d}:{:02d} +0000'.format(minutes, seconds)
        
        log = '{} - - [{}] "{} {} HTTP/1.1" {} {} "-" "{}"'.format(
            ip, timestamp, method, path, status, size, user_agent
        )
        logs.append(log)
    
    return logs


def generate_nginx_logs(num_lines=10000):
    """Generate realistic Nginx access logs."""
    import random
    
    ips = ['10.0.0.{}'.format(i) for i in range(1, 100)]
    methods = ['GET', 'POST']
    paths = ['/index.html', '/static/css/main.css', '/static/js/app.js', '/api/v1/data']
    statuses = ['200', '304', '404']
    
    logs = []
    for i in range(num_lines):
        ip = random.choice(ips)
        method = random.choice(methods)
        path = random.choice(paths)
        status = random.choice(statuses)
        size = random.randint(0, 10000)
        
        minutes = i // 60
        seconds = i % 60
        timestamp = '01/Jan/2024:10:{:02d}:{:02d} +0000'.format(minutes, seconds)
        
        log = '{} - - [{}] "{} {} HTTP/1.1" {} {} "-" "Mozilla/5.0"'.format(
            ip, timestamp, method, path, status, size
        )
        logs.append(log)
    
    return logs


def generate_syslog(num_lines=10000):
    """Generate realistic syslog entries."""
    import random
    
    hosts = ['server1', 'server2', 'server3']
    processes = ['sshd', 'systemd', 'kernel', 'cron']
    levels = ['INFO', 'WARNING', 'ERROR', 'DEBUG']
    messages = [
        'Connection established from 192.168.1.100',
        'Service started successfully',
        'Configuration reloaded',
        'Backup completed',
        'Disk usage at 75%',
    ]
    
    logs = []
    for i in range(num_lines):
        month = 'Jan'
        day = (i // 1000) + 1
        hour = (i // 3600) % 24
        minute = (i // 60) % 60
        second = i % 60
        
        host = random.choice(hosts)
        process = random.choice(processes)
        pid = random.randint(1000, 9999)
        level = random.choice(levels)
        message = random.choice(messages)
        
        log = '{} {:2d} {:02d}:{:02d}:{:02d} {} {}[{}]: {} {}'.format(
            month, day, hour, minute, second, host, process, pid, level, message
        )
        logs.append(log)
    
    return logs


def benchmark_compressor(name, compress_func, decompress_func, data):
    """Benchmark a compression function."""
    original_size = len(data)
    
    # Compress
    start_time = time.time()
    compressed = compress_func(data)
    compress_time = time.time() - start_time
    compressed_size = len(compressed)
    
    # Decompress
    start_time = time.time()
    decompressed = decompress_func(compressed)
    decompress_time = time.time() - start_time
    
    # Verify
    success = (decompressed == data)
    
    return {
        'name': name,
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
    
    return benchmark_compressor('LogZip', compress, decompress, data)


def benchmark_gzip(logs):
    """Benchmark gzip."""
    data = '\n'.join(logs).encode('utf-8')
    
    def compress(d):
        return gzip.compress(d, compresslevel=9)
    
    def decompress(d):
        return gzip.decompress(d)
    
    return benchmark_compressor('gzip -9', compress, decompress, data)


def benchmark_bzip2(logs):
    """Benchmark bzip2."""
    data = '\n'.join(logs).encode('utf-8')
    
    def compress(d):
        return bz2.compress(d, compresslevel=9)
    
    def decompress(d):
        return bz2.decompress(d)
    
    return benchmark_compressor('bzip2 -9', compress, decompress, data)


def benchmark_xz(logs):
    """Benchmark xz (if available)."""
    try:
        import lzma
        data = '\n'.join(logs).encode('utf-8')
        
        def compress(d):
            return lzma.compress(d, preset=9)
        
        def decompress(d):
            return lzma.decompress(d)
        
        return benchmark_compressor('xz -9', compress, decompress, data)
    except ImportError:
        return None


def print_results(log_type, results):
    """Print benchmark results."""
    print("\n" + "=" * 80)
    print("{} LOGS COMPRESSION BENCHMARK".format(log_type.upper()))
    print("=" * 80)
    
    # Sort by compression ratio
    results = sorted(results, key=lambda x: x['ratio'])
    
    print("\n{:<15} {:<12} {:<12} {:<10} {:<12} {:<12}".format(
        "Compressor", "Original", "Compressed", "Ratio", "Comp Time", "Decomp Time"
    ))
    print("-" * 80)
    
    for r in results:
        print("{:<15} {:<12} {:<12} {:<10.2f}% {:<12.3f}s {:<12.3f}s".format(
            r['name'],
            format_size(r['original_size']),
            format_size(r['compressed_size']),
            r['ratio'] * 100,
            r['compress_time'],
            r['decompress_time']
        ))
    
    # Calculate improvements
    print("\n" + "-" * 80)
    print("COMPRESSION RATIO COMPARISON:")
    print("-" * 80)
    
    logzip_result = next((r for r in results if r['name'] == 'LogZip'), None)
    if logzip_result:
        for r in results:
            if r['name'] != 'LogZip':
                improvement = ((r['ratio'] - logzip_result['ratio']) / r['ratio']) * 100
                if improvement > 0:
                    print("LogZip is {:.1f}% BETTER than {}".format(improvement, r['name']))
                else:
                    print("LogZip is {:.1f}% WORSE than {}".format(-improvement, r['name']))


def main():
    """Run comprehensive benchmark."""
    print("LogZip Compression Benchmark")
    print("Generating test data...")
    
    # Test with different log types
    test_cases = [
        ('Apache', generate_apache_logs(2000)),
        ('Nginx', generate_nginx_logs(2000)),
        ('Syslog', generate_syslog(2000)),
    ]
    
    for log_type, logs in test_cases:
        print("\nBenchmarking {} logs ({} lines)...".format(log_type, len(logs)))
        
        results = []
        
        # LogZip
        print("  Testing LogZip...")
        results.append(benchmark_logzip(logs))
        
        # gzip
        print("  Testing gzip...")
        results.append(benchmark_gzip(logs))
        
        # bzip2
        print("  Testing bzip2...")
        results.append(benchmark_bzip2(logs))
        
        # xz
        print("  Testing xz...")
        xz_result = benchmark_xz(logs)
        if xz_result:
            results.append(xz_result)
        
        # Print results
        print_results(log_type, results)
        
        # Generate HTML report
        try:
            try:
                from .report_generator import generate_html_report
            except SystemError:
                from report_generator import generate_html_report
            generate_html_report(results, "benchmark_report_{}.html".format(log_type))
        except ImportError:
            print("Report generator not found.")
    
    print("\n" + "=" * 80)
    print("BENCHMARK COMPLETE")
    print("=" * 80)


if __name__ == '__main__':
    main()
