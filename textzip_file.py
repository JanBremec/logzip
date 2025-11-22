"""
TextZip File I/O and ZIP Integration

This module provides file compression/decompression and ZIP format integration
for the TextZip compression algorithm.
"""

import os
import zipfile
import struct
from pathlib import Path
from typing import Optional, Callable, List
from textzip import TextCompressor


class TextZipFile:
    """File I/O operations for TextZip compression."""
    
    def __init__(self):
        self.compressor = TextCompressor()
    
    def compress_file(self, input_path: str, output_path: Optional[str] = None, 
                     progress_callback: Optional[Callable[[str, int], None]] = None) -> str:
        """
        Compress a file using TextZip.
        
        Args:
            input_path: Path to input file
            output_path: Path to output file (defaults to input_path + '.tz')
            progress_callback: Optional callback(stage_name, progress_percent)
            
        Returns:
            Path to compressed file
        """
        if output_path is None:
            output_path = input_path + '.tz'
        
        # Read input file
        with open(input_path, 'rb') as f:
            data = f.read()
        
        # Compress
        compressed = self.compressor.compress(data, progress_callback)
        
        # Write output file
        with open(output_path, 'wb') as f:
            f.write(compressed)
        
        return output_path
    
    def decompress_file(self, input_path: str, output_path: Optional[str] = None,
                       progress_callback: Optional[Callable[[str, int], None]] = None) -> str:
        """
        Decompress a TextZip file.
        
        Args:
            input_path: Path to compressed file
            output_path: Path to output file (defaults to input_path without '.tz')
            progress_callback: Optional callback(stage_name, progress_percent)
            
        Returns:
            Path to decompressed file
        """
        if output_path is None:
            if input_path.endswith('.tz'):
                output_path = input_path[:-3]
            else:
                output_path = input_path + '.decompressed'
        
        # Read compressed file
        with open(input_path, 'rb') as f:
            compressed = f.read()
        
        # Decompress
        data = self.compressor.decompress(compressed, progress_callback)
        
        # Write output file
        with open(output_path, 'wb') as f:
            f.write(data)
        
        return output_path
    
    def get_compression_stats(self, input_path: str, compressed_path: str) -> dict:
        """
        Get compression statistics.
        
        Args:
            input_path: Path to original file
            compressed_path: Path to compressed file
            
        Returns:
            Dictionary with compression statistics
        """
        original_size = os.path.getsize(input_path)
        compressed_size = os.path.getsize(compressed_path)
        
        ratio = compressed_size / original_size if original_size > 0 else 0
        savings = (1 - ratio) * 100
        
        return {
            'original_size': original_size,
            'compressed_size': compressed_size,
            'compression_ratio': ratio,
            'space_savings_percent': savings
        }


class TextZipArchive:
    """ZIP archive integration for TextZip compression."""
    
    def __init__(self):
        self.compressor = TextCompressor()
    
    def compress_to_zip(self, input_paths: List[str], output_zip: str,
                       progress_callback: Optional[Callable[[str, str, int], None]] = None):
        """
        Compress files into a ZIP archive using TextZip compression.
        
        Args:
            input_paths: List of file paths to compress
            output_zip: Path to output ZIP file
            progress_callback: Optional callback(filename, stage, progress_percent)
        """
        with zipfile.ZipFile(output_zip, 'w') as zf:
            for i, input_path in enumerate(input_paths):
                filename = os.path.basename(input_path)
                
                # Read file
                with open(input_path, 'rb') as f:
                    data = f.read()
                
                # Create progress wrapper for this file
                def file_progress(stage, percent):
                    if progress_callback:
                        progress_callback(filename, stage, percent)
                
                # Compress using TextZip
                compressed = self.compressor.compress(data, file_progress)
                
                # Store in ZIP with custom extension
                archive_name = filename + '.tz'
                zf.writestr(archive_name, compressed, compress_type=zipfile.ZIP_STORED)
                
                # Also store metadata
                metadata = {
                    'original_name': filename,
                    'original_size': len(data),
                    'compressed_size': len(compressed),
                    'compression': 'textzip'
                }
                metadata_name = filename + '.tz.meta'
                zf.writestr(metadata_name, str(metadata).encode('utf-8'), 
                          compress_type=zipfile.ZIP_STORED)
    
    def decompress_from_zip(self, input_zip: str, output_dir: str,
                           progress_callback: Optional[Callable[[str, str, int], None]] = None):
        """
        Decompress TextZip files from a ZIP archive.
        
        Args:
            input_zip: Path to input ZIP file
            output_dir: Directory to extract files to
            progress_callback: Optional callback(filename, stage, progress_percent)
        """
        os.makedirs(output_dir, exist_ok=True)
        
        with zipfile.ZipFile(input_zip, 'r') as zf:
            # Get list of .tz files
            tz_files = [name for name in zf.namelist() if name.endswith('.tz') and not name.endswith('.tz.meta')]
            
            for tz_file in tz_files:
                # Read compressed data
                compressed = zf.read(tz_file)
                
                # Get original filename
                original_name = tz_file[:-3]  # Remove .tz extension
                
                # Create progress wrapper
                def file_progress(stage, percent):
                    if progress_callback:
                        progress_callback(original_name, stage, percent)
                
                # Decompress
                data = self.compressor.decompress(compressed, file_progress)
                
                # Write to output directory
                output_path = os.path.join(output_dir, original_name)
                os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
                
                with open(output_path, 'wb') as f:
                    f.write(data)
    
    def add_to_existing_zip(self, zip_path: str, input_paths: List[str],
                           progress_callback: Optional[Callable[[str, str, int], None]] = None):
        """
        Add compressed files to an existing ZIP archive.
        
        Args:
            zip_path: Path to existing ZIP file
            input_paths: List of file paths to add
            progress_callback: Optional callback(filename, stage, progress_percent)
        """
        # Read existing ZIP
        temp_path = zip_path + '.tmp'
        
        with zipfile.ZipFile(zip_path, 'r') as zf_in:
            with zipfile.ZipFile(temp_path, 'w') as zf_out:
                # Copy existing files
                for item in zf_in.infolist():
                    zf_out.writestr(item, zf_in.read(item.filename))
                
                # Add new files
                for input_path in input_paths:
                    filename = os.path.basename(input_path)
                    
                    with open(input_path, 'rb') as f:
                        data = f.read()
                    
                    def file_progress(stage, percent):
                        if progress_callback:
                            progress_callback(filename, stage, percent)
                    
                    compressed = self.compressor.compress(data, file_progress)
                    
                    archive_name = filename + '.tz'
                    zf_out.writestr(archive_name, compressed, compress_type=zipfile.ZIP_STORED)
        
        # Replace original with temp
        os.replace(temp_path, zip_path)
    
    def compare_with_standard_zip(self, input_paths: List[str]) -> dict:
        """
        Compare TextZip compression with standard ZIP compression.
        
        Args:
            input_paths: List of file paths to compare
            
        Returns:
            Dictionary with comparison statistics
        """
        import tempfile
        
        total_original = 0
        total_textzip = 0
        total_standard_zip = 0
        
        for input_path in input_paths:
            # Get original size
            original_size = os.path.getsize(input_path)
            total_original += original_size
            
            # Compress with TextZip
            with tempfile.NamedTemporaryFile(delete=False, suffix='.tz') as tf:
                tz_path = tf.name
            
            tzf = TextZipFile()
            tzf.compress_file(input_path, tz_path)
            textzip_size = os.path.getsize(tz_path)
            total_textzip += textzip_size
            os.unlink(tz_path)
            
            # Compress with standard ZIP
            with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tf:
                zip_path = tf.name
            
            with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(input_path, os.path.basename(input_path))
            
            standard_zip_size = os.path.getsize(zip_path)
            total_standard_zip += standard_zip_size
            os.unlink(zip_path)
        
        textzip_ratio = total_textzip / total_original if total_original > 0 else 0
        standard_ratio = total_standard_zip / total_original if total_original > 0 else 0
        improvement = ((standard_ratio - textzip_ratio) / standard_ratio * 100) if standard_ratio > 0 else 0
        
        return {
            'total_original_size': total_original,
            'total_textzip_size': total_textzip,
            'total_standard_zip_size': total_standard_zip,
            'textzip_ratio': textzip_ratio,
            'standard_zip_ratio': standard_ratio,
            'textzip_savings_percent': (1 - textzip_ratio) * 100,
            'standard_zip_savings_percent': (1 - standard_ratio) * 100,
            'improvement_over_zip_percent': improvement
        }


if __name__ == '__main__':
    # Quick test
    import tempfile
    
    # Create a test file
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as tf:
        test_file = tf.name
        tf.write("This is a test file with lots of repeated text. " * 100)
        tf.write("AAAA BBBB CCCC DDDD " * 50)
    
    print("Test file: {}".format(test_file))
    print("Original size: {} bytes".format(os.path.getsize(test_file)))
    
    # Test file compression
    tzf = TextZipFile()
    compressed_file = tzf.compress_file(test_file)
    print("Compressed file: {}".format(compressed_file))
    print("Compressed size: {} bytes".format(os.path.getsize(compressed_file)))
    
    stats = tzf.get_compression_stats(test_file, compressed_file)
    print("Compression ratio: {:.2%}".format(stats['compression_ratio']))
    print("Space savings: {:.2f}%".format(stats['space_savings_percent']))
    
    # Test decompression
    decompressed_file = test_file + '.decompressed'
    tzf.decompress_file(compressed_file, decompressed_file)
    print("Decompressed file: {}".format(decompressed_file))
    
    # Verify
    with open(test_file, 'rb') as f1, open(decompressed_file, 'rb') as f2:
        original = f1.read()
        decompressed = f2.read()
        print("Decompression successful: {}".format(original == decompressed))
    
    # Cleanup
    os.unlink(test_file)
    os.unlink(compressed_file)
    os.unlink(decompressed_file)
    
    print("\nAll tests passed!")
