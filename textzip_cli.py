#!/usr/bin/env python
"""
TextZip Command-Line Interface

Provides command-line tools for compressing and decompressing files using TextZip.
"""

import os
import sys
import argparse
import time
from textzip_file import TextZipFile, TextZipArchive


def format_size(bytes_size):
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_size < 1024.0:
            return "{:.2f} {}".format(bytes_size, unit)
        bytes_size /= 1024.0
    return "{:.2f} TB".format(bytes_size)


def progress_bar(current, total, prefix='', suffix='', length=50):
    """Display a progress bar."""
    filled = int(length * current // total)
    bar = '=' * filled + '-' * (length - filled)
    percent = 100 * (current / float(total))
    sys.stdout.write('\r{} [{}] {:.1f}% {}'.format(prefix, bar, percent, suffix))
    sys.stdout.flush()


def compress_command(args):
    """Handle compress command."""
    tzf = TextZipFile()
    
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    output = args.output if args.output else args.input + '.tz'
    
    print("Compressing: {}".format(args.input))
    print("Output: {}".format(output))
    
    start_time = time.time()
    
    if args.verbose:
        def progress_callback(stage, percent):
            progress_bar(percent, 100, prefix='Progress:', suffix=stage, length=40)
        
        compressed_path = tzf.compress_file(args.input, output, progress_callback)
        print()  # New line after progress bar
    else:
        compressed_path = tzf.compress_file(args.input, output)
    
    elapsed = time.time() - start_time
    
    # Show statistics
    stats = tzf.get_compression_stats(args.input, compressed_path)
    print("\nCompression Statistics:")
    print("  Original size:   {}".format(format_size(stats['original_size'])))
    print("  Compressed size: {}".format(format_size(stats['compressed_size'])))
    print("  Compression ratio: {:.2f}%".format(stats['compression_ratio'] * 100))
    print("  Space savings:   {:.2f}%".format(stats['space_savings_percent']))
    print("  Time elapsed:    {:.2f}s".format(elapsed))
    
    return 0


def decompress_command(args):
    """Handle decompress command."""
    tzf = TextZipFile()
    
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    output = args.output
    if not output:
        if args.input.endswith('.tz'):
            output = args.input[:-3]
        else:
            output = args.input + '.decompressed'
    
    print("Decompressing: {}".format(args.input))
    print("Output: {}".format(output))
    
    start_time = time.time()
    
    if args.verbose:
        def progress_callback(stage, percent):
            progress_bar(percent, 100, prefix='Progress:', suffix=stage, length=40)
        
        decompressed_path = tzf.decompress_file(args.input, output, progress_callback)
        print()  # New line after progress bar
    else:
        decompressed_path = tzf.decompress_file(args.input, output)
    
    elapsed = time.time() - start_time
    
    original_size = os.path.getsize(args.input)
    decompressed_size = os.path.getsize(decompressed_path)
    
    print("\nDecompression Statistics:")
    print("  Compressed size:   {}".format(format_size(original_size)))
    print("  Decompressed size: {}".format(format_size(decompressed_size)))
    print("  Time elapsed:      {:.2f}s".format(elapsed))
    
    return 0


def zip_command(args):
    """Handle ZIP archive creation."""
    tza = TextZipArchive()
    
    # Check all input files exist
    for input_file in args.inputs:
        if not os.path.exists(input_file):
            print("Error: Input file '{}' not found".format(input_file))
            return 1
    
    print("Creating ZIP archive: {}".format(args.output))
    print("Files to compress: {}".format(len(args.inputs)))
    
    start_time = time.time()
    
    if args.verbose:
        current_file = [0]
        
        def progress_callback(filename, stage, percent):
            prefix = "[{}/{}] {}".format(current_file[0] + 1, len(args.inputs), filename)
            progress_bar(percent, 100, prefix=prefix, suffix=stage, length=30)
            if percent == 100:
                current_file[0] += 1
                print()
        
        tza.compress_to_zip(args.inputs, args.output, progress_callback)
    else:
        tza.compress_to_zip(args.inputs, args.output)
    
    elapsed = time.time() - start_time
    
    print("\nZIP archive created successfully")
    print("  Archive size: {}".format(format_size(os.path.getsize(args.output))))
    print("  Time elapsed: {:.2f}s".format(elapsed))
    
    return 0


def unzip_command(args):
    """Handle ZIP archive extraction."""
    tza = TextZipArchive()
    
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    output_dir = args.output if args.output else '.'
    
    print("Extracting ZIP archive: {}".format(args.input))
    print("Output directory: {}".format(output_dir))
    
    start_time = time.time()
    
    if args.verbose:
        def progress_callback(filename, stage, percent):
            progress_bar(percent, 100, prefix=filename, suffix=stage, length=30)
            if percent == 100:
                print()
        
        tza.decompress_from_zip(args.input, output_dir, progress_callback)
    else:
        tza.decompress_from_zip(args.input, output_dir)
    
    elapsed = time.time() - start_time
    
    print("\nExtraction complete")
    print("  Time elapsed: {:.2f}s".format(elapsed))
    
    return 0


def benchmark_command(args):
    """Handle benchmark command."""
    import zipfile
    import tempfile
    
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    print("Benchmarking compression: {}".format(args.input))
    print("=" * 60)
    
    original_size = os.path.getsize(args.input)
    print("\nOriginal file size: {}".format(format_size(original_size)))
    
    # Test TextZip
    print("\n[1/2] Testing TextZip compression...")
    tzf = TextZipFile()
    
    with tempfile.NamedTemporaryFile(delete=False, suffix='.tz') as tf:
        tz_path = tf.name
    
    start_time = time.time()
    tzf.compress_file(args.input, tz_path)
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
    print("[2/2] Testing standard ZIP compression...")
    
    with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tf:
        zip_path = tf.name
    
    start_time = time.time()
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(args.input, os.path.basename(args.input))
    zip_compress_time = time.time() - start_time
    zip_size = os.path.getsize(zip_path)
    
    start_time = time.time()
    with zipfile.ZipFile(zip_path, 'r') as zf:
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            decomp_path = tf.name
        with open(decomp_path, 'wb') as f:
            f.write(zf.read(os.path.basename(args.input)))
    zip_decompress_time = time.time() - start_time
    
    os.unlink(zip_path)
    os.unlink(decomp_path)
    
    # Display results
    print("\n" + "=" * 60)
    print("BENCHMARK RESULTS")
    print("=" * 60)
    
    print("\nTextZip:")
    print("  Compressed size:    {}".format(format_size(tz_size)))
    print("  Compression ratio:  {:.2f}%".format(tz_size / original_size * 100))
    print("  Space savings:      {:.2f}%".format((1 - tz_size / original_size) * 100))
    print("  Compression time:   {:.3f}s".format(tz_compress_time))
    print("  Decompression time: {:.3f}s".format(tz_decompress_time))
    
    print("\nStandard ZIP (DEFLATE):")
    print("  Compressed size:    {}".format(format_size(zip_size)))
    print("  Compression ratio:  {:.2f}%".format(zip_size / original_size * 100))
    print("  Space savings:      {:.2f}%".format((1 - zip_size / original_size) * 100))
    print("  Compression time:   {:.3f}s".format(zip_compress_time))
    print("  Decompression time: {:.3f}s".format(zip_decompress_time))
    
    print("\nComparison:")
    if tz_size < zip_size:
        improvement = (zip_size - tz_size) / zip_size * 100
        print("  TextZip is {:.2f}% SMALLER than ZIP".format(improvement))
    else:
        difference = (tz_size - zip_size) / zip_size * 100
        print("  TextZip is {:.2f}% LARGER than ZIP".format(difference))
    
    print("=" * 60)
    
    return 0


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='TextZip - Advanced text compression tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  textzip compress file.txt                    # Compress file.txt
  textzip decompress file.txt.tz               # Decompress file.txt.tz
  textzip zip -o archive.zip file1.txt file2.txt  # Create ZIP archive
  textzip unzip archive.zip -o output_dir      # Extract ZIP archive
  textzip benchmark file.txt                   # Compare with standard ZIP
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # Compress command
    compress_parser = subparsers.add_parser('compress', help='Compress a file')
    compress_parser.add_argument('input', help='Input file to compress')
    compress_parser.add_argument('-o', '--output', help='Output file (default: input + .tz)')
    compress_parser.add_argument('-v', '--verbose', action='store_true', help='Show progress')
    
    # Decompress command
    decompress_parser = subparsers.add_parser('decompress', help='Decompress a file')
    decompress_parser.add_argument('input', help='Input file to decompress')
    decompress_parser.add_argument('-o', '--output', help='Output file')
    decompress_parser.add_argument('-v', '--verbose', action='store_true', help='Show progress')
    
    # ZIP command
    zip_parser = subparsers.add_parser('zip', help='Create ZIP archive with TextZip compression')
    zip_parser.add_argument('inputs', nargs='+', help='Input files to compress')
    zip_parser.add_argument('-o', '--output', required=True, help='Output ZIP file')
    zip_parser.add_argument('-v', '--verbose', action='store_true', help='Show progress')
    
    # Unzip command
    unzip_parser = subparsers.add_parser('unzip', help='Extract ZIP archive')
    unzip_parser.add_argument('input', help='Input ZIP file')
    unzip_parser.add_argument('-o', '--output', help='Output directory (default: current directory)')
    unzip_parser.add_argument('-v', '--verbose', action='store_true', help='Show progress')
    
    # Benchmark command
    benchmark_parser = subparsers.add_parser('benchmark', help='Benchmark against standard ZIP')
    benchmark_parser.add_argument('input', help='Input file to benchmark')
    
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
        elif args.command == 'zip':
            return zip_command(args)
        elif args.command == 'unzip':
            return unzip_command(args)
        elif args.command == 'benchmark':
            return benchmark_command(args)
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        return 130
    except Exception as e:
        print("Error: {}".format(str(e)))
        if args.verbose if hasattr(args, 'verbose') else False:
            import traceback
            traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
