#!/usr/bin/env python
"""
LogZip CLI - Command-line interface for log compression

Optimized compression for server logs.
"""

import os
import sys
import argparse
import time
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


def compress_command(args):
    """Compress a log file."""
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    output = args.output if args.output else args.input + '.lz'
    
    print("Compressing log file: {}".format(args.input))
    print("Output: {}".format(output))
    
    # Read log file
    with open(args.input, 'r', encoding='utf-8', errors='ignore') as f:
        lines = [line.rstrip('\n') for line in f]
    
    original_size = os.path.getsize(args.input)
    print("Original size: {}".format(format_size(original_size)))
    print("Log lines: {}".format(len(lines)))
    
    # Compress
    start_time = time.time()
    compressor = LogZipCompressor()
    compressed = compressor.compress_logs(lines)
    compress_time = time.time() - start_time
    
    # Write compressed file
    with open(output, 'wb') as f:
        f.write(compressed)
    
    compressed_size = len(compressed)
    
    print("\nCompression complete!")
    print("  Compressed size: {}".format(format_size(compressed_size)))
    print("  Compression ratio: {:.2f}%".format(compressed_size / original_size * 100))
    print("  Space savings: {:.2f}%".format((1 - compressed_size / original_size) * 100))
    print("  Time: {:.2f}s".format(compress_time))
    print("  Speed: {:.2f} MB/s".format(original_size / compress_time / 1024 / 1024))
    
    return 0


def decompress_command(args):
    """Decompress a log file."""
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    output = args.output
    if not output:
        if args.input.endswith('.lz'):
            output = args.input[:-3]
        else:
            output = args.input + '.decompressed'
    
    print("Decompressing: {}".format(args.input))
    print("Output: {}".format(output))
    
    # Read compressed file
    with open(args.input, 'rb') as f:
        compressed = f.read()
    
    compressed_size = len(compressed)
    print("Compressed size: {}".format(format_size(compressed_size)))
    
    # Decompress
    start_time = time.time()
    compressor = LogZipCompressor()
    lines = compressor.decompress_logs(compressed)
    decompress_time = time.time() - start_time
    
    # Write decompressed file
    with open(output, 'w', encoding='utf-8') as f:
        for line in lines:
            f.write(line + '\n')
    
    decompressed_size = os.path.getsize(output)
    
    print("\nDecompression complete!")
    print("  Decompressed size: {}".format(format_size(decompressed_size)))
    print("  Log lines: {}".format(len(lines)))
    print("  Time: {:.2f}s".format(decompress_time))
    print("  Speed: {:.2f} MB/s".format(decompressed_size / decompress_time / 1024 / 1024))
    
    return 0


def info_command(args):
    """Show information about compressed file."""
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    # Read compressed file
    with open(args.input, 'rb') as f:
        compressed = f.read()
    
    try:
        compressor = LogZipCompressor()
        # Parse header to get metadata
        import struct
        import pickle
        
        offset = 5  # Skip magic and version
        metadata_len = struct.unpack('<I', compressed[offset:offset+4])[0]
        offset += 4
        metadata = pickle.loads(compressed[offset:offset+metadata_len])
        
        print("LogZip Compressed File Information")
        print("=" * 50)
        print("File: {}".format(args.input))
        print("Compressed size: {}".format(format_size(len(compressed))))
        print("\nMetadata:")
        print("  Format: {}".format(metadata.get('format', 'unknown')))
        print("  Log lines: {}".format(metadata.get('num_lines', 0)))
        print("  Pattern dictionary size: {}".format(len(metadata.get('pattern_dict', {}))))
        print("  Status codes: {}".format(len(metadata.get('status_dict', {}))))
        
        return 0
    except Exception as e:
        print("Error reading file: {}".format(str(e)))
        return 1


def benchmark_command(args):
    """Benchmark against other compressors."""
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    import gzip
    import bz2
    
    print("Benchmarking: {}".format(args.input))
    print("=" * 60)
    
    # Read log file
    with open(args.input, 'r', encoding='utf-8', errors='ignore') as f:
        lines = [line.rstrip('\n') for line in f]
    
    data = '\n'.join(lines).encode('utf-8')
    original_size = len(data)
    
    print("\nOriginal size: {}".format(format_size(original_size)))
    print("Log lines: {}".format(len(lines)))
    
    results = []
    
    # Test LogZip
    print("\n[1/3] Testing LogZip...")
    start_time = time.time()
    compressor = LogZipCompressor()
    logzip_compressed = compressor.compress_logs(lines)
    logzip_time = time.time() - start_time
    results.append(('LogZip', len(logzip_compressed), logzip_time))
    
    # Test gzip
    print("[2/3] Testing gzip...")
    start_time = time.time()
    gzip_compressed = gzip.compress(data, compresslevel=9)
    gzip_time = time.time() - start_time
    results.append(('gzip -9', len(gzip_compressed), gzip_time))
    
    # Test bzip2
    print("[3/3] Testing bzip2...")
    start_time = time.time()
    bzip2_compressed = bz2.compress(data, compresslevel=9)
    bzip2_time = time.time() - start_time
    results.append(('bzip2 -9', len(bzip2_compressed), bzip2_time))
    
    # Print results
    print("\n" + "=" * 60)
    print("BENCHMARK RESULTS")
    print("=" * 60)
    
    print("\n{:<15} {:<15} {:<10} {:<10}".format(
        "Compressor", "Size", "Ratio", "Time"
    ))
    print("-" * 60)
    
    for name, size, comp_time in sorted(results, key=lambda x: x[1]):
        ratio = size / original_size * 100
        print("{:<15} {:<15} {:<10.2f}% {:<10.3f}s".format(
            name, format_size(size), ratio, comp_time
        ))
    
    # Show improvements
    print("\n" + "=" * 60)
    logzip_size = next(s for n, s, t in results if n == 'LogZip')
    
    for name, size, _ in results:
        if name != 'LogZip':
            improvement = ((size - logzip_size) / size) * 100
            if improvement > 0:
                print("LogZip is {:.1f}% BETTER than {}".format(improvement, name))
            else:
                print("LogZip is {:.1f}% WORSE than {}".format(-improvement, name))
    
    print("=" * 60)
    
    return 0


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='LogZip - Optimized server log compression',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  logzip compress access.log                    # Compress log file
  logzip decompress access.log.lz               # Decompress log file
  logzip info access.log.lz                     # Show file info
  logzip benchmark access.log                   # Compare with gzip/bzip2
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # Compress command
    compress_parser = subparsers.add_parser('compress', help='Compress a log file')
    compress_parser.add_argument('input', help='Input log file')
    compress_parser.add_argument('-o', '--output', help='Output file (default: input + .lz)')
    
    # Decompress command
    decompress_parser = subparsers.add_parser('decompress', help='Decompress a log file')
    decompress_parser.add_argument('input', help='Input compressed file')
    decompress_parser.add_argument('-o', '--output', help='Output file')
    
    # Info command
    info_parser = subparsers.add_parser('info', help='Show compressed file info')
    info_parser.add_argument('input', help='Compressed file')
    
    # Benchmark command
    benchmark_parser = subparsers.add_parser('benchmark', help='Benchmark against other compressors')
    benchmark_parser.add_argument('input', help='Log file to benchmark')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Execute command
    try:
        if args.command == 'compress':
            return compress_command(args)
        elif args.command == 'decompress':
            return decompress_command(args)
        elif args.command == 'info':
            return info_command(args)
        elif args.command == 'benchmark':
            return benchmark_command(args)
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        return 130
    except Exception as e:
        print("Error: {}".format(str(e)))
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
