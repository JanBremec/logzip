#!/usr/bin/env python
"""
Ultra Log Compressor CLI
"""

import os
import sys
import argparse
import time
try:
    from .ulc_core import UltraLogCompressor
except SystemError:
    from ulc_core import UltraLogCompressor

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
    
    output = args.output if args.output else args.input + '.ulc'
    
    print("Compressing log file: {}".format(args.input))
    print("Output: {}".format(output))
    
    # Read log file
    try:
        with open(args.input, 'r', encoding='utf-8', errors='ignore') as f:
            lines = [line.rstrip('\n') for line in f]
    except Exception as e:
        print("Error reading input file: {}".format(e))
        return 1

    if not lines:
        print("Warning: Input file is empty")
        return 0
        
    print("Log lines: {}".format(len(lines)))
    
    # Compress
    compressor = UltraLogCompressor()
    try:
        orig_size, comp_size, duration = compressor.save_to_file(lines, output)
    except Exception as e:
        print("Error during compression: {}".format(e))
        import traceback
        traceback.print_exc()
        return 1
    
    print("\nCompression complete!")
    print("  Original size:   {}".format(format_size(orig_size)))
    print("  Compressed size: {}".format(format_size(comp_size)))
    print("  Ratio:           {:.2f}".format(orig_size / comp_size if comp_size > 0 else 0))
    print("  Space savings:   {:.2f}%".format((1 - comp_size / orig_size) * 100 if orig_size > 0 else 0))
    print("  Time:            {:.3f}s".format(duration))
    print("  Speed:           {:.2f} MB/s".format(orig_size / duration / 1024 / 1024 if duration > 0 else 0))
    
    return 0

def decompress_command(args):
    """Decompress a log file."""
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
    
    output = args.output
    if not output:
        if args.input.endswith('.ulc'):
            output = args.input[:-4]
        else:
            output = args.input + '.decompressed'
            
    print("Decompressing: {}".format(args.input))
    print("Output: {}".format(output))
    
    compressor = UltraLogCompressor()
    try:
        lines, duration = compressor.load_from_file(args.input)
    except Exception as e:
        print("Error during decompression: {}".format(e))
        return 1
        
    # Write output
    try:
        with open(output, 'w', encoding='utf-8') as f:
            for line in lines:
                f.write(line + '\n')
    except Exception as e:
        print("Error writing output file: {}".format(e))
        return 1
        
    decomp_size = os.path.getsize(output)
    
    print("\nDecompression complete!")
    print("  Restored lines:  {}".format(len(lines)))
    print("  Restored size:   {}".format(format_size(decomp_size)))
    print("  Time:            {:.3f}s".format(duration))
    print("  Speed:           {:.2f} MB/s".format(decomp_size / duration / 1024 / 1024 if duration > 0 else 0))
    
    return 0

def info_command(args):
    """Show info about compressed file (requires full decompression currently)."""
    if not os.path.exists(args.input):
        print("Error: Input file '{}' not found".format(args.input))
        return 1
        
    print("Analyzing: {}".format(args.input))
    file_size = os.path.getsize(args.input)
    print("File size: {}".format(format_size(file_size)))
    
    # Since we don't have a separate header yet, we have to decompress to get stats
    # This is slow but accurate
    print("Reading file contents (this may take a moment)...")
    
    compressor = UltraLogCompressor()
    try:
        lines, duration = compressor.load_from_file(args.input)
        print("\nContent Information:")
        print("  Log lines: {}".format(len(lines)))
        print("  Decompressed size (approx): {}".format(format_size(sum(len(l)+1 for l in lines))))
        print("  Compression Ratio: {:.2f}".format(sum(len(l)+1 for l in lines) / file_size))
    except Exception as e:
        print("Error analyzing file: {}".format(e))
        return 1
        
    return 0

def main():
    parser = argparse.ArgumentParser(
        description='Ultra Log Compressor (ULC) - The "Beat Everything" Compressor',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    subparsers = parser.add_subparsers(dest='command', help='Command')
    
    # Compress
    cmd_compress = subparsers.add_parser('compress', help='Compress log file')
    cmd_compress.add_argument('input', help='Input log file')
    cmd_compress.add_argument('-o', '--output', help='Output file')
    
    # Decompress
    cmd_decompress = subparsers.add_parser('decompress', help='Decompress log file')
    cmd_decompress.add_argument('input', help='Input .ulc file')
    cmd_decompress.add_argument('-o', '--output', help='Output file')
    
    # Info
    cmd_info = subparsers.add_parser('info', help='Show file info')
    cmd_info.add_argument('input', help='Input .ulc file')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
        
    if args.command == 'compress':
        return compress_command(args)
    elif args.command == 'decompress':
        return decompress_command(args)
    elif args.command == 'info':
        return info_command(args)
        
    return 0

if __name__ == '__main__':
    sys.exit(main())
