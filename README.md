# TextZip - Advanced Text Compression Algorithm

A Python implementation of a multi-stage text compression algorithm that combines Burrows-Wheeler Transform (BWT), Move-to-Front (MTF) encoding, Run-Length Encoding (RLE), and Huffman coding.

## Features

- **Multi-stage compression pipeline** for optimal text compression
- **ZIP format integration** for compatibility with standard tools
- **Command-line interface** for easy file compression
- **Comprehensive test suite** with 26 unit tests
- **Benchmarking tools** to compare with standard ZIP
- **Python 3.5+ compatible**

## Algorithm Overview

TextZip uses a four-stage compression pipeline:

1. **BWT (Burrows-Wheeler Transform)** - Rearranges characters to group similar ones together
2. **MTF (Move-to-Front)** - Reduces entropy by exploiting locality of reference
3. **RLE (Run-Length Encoding)** - Compresses runs of repeated bytes (especially zeros from MTF)
4. **Huffman Coding** - Optimal prefix coding for final compression

This combination is particularly effective for text data with repetitive patterns.

## Installation

No external dependencies required! Just Python 3.5 or higher.

```bash
# Clone or download the files
cd untitled\ folder\ 3
```

## Usage

### Command-Line Interface

```bash
# Compress a file
python textzip_cli.py compress input.txt

# Compress with progress display
python textzip_cli.py compress input.txt -v

# Decompress a file
python textzip_cli.py decompress input.txt.tz

# Create ZIP archive with TextZip compression
python textzip_cli.py zip -o archive.zip file1.txt file2.txt file3.txt

# Extract ZIP archive
python textzip_cli.py unzip archive.zip -o output_dir

# Benchmark against standard ZIP
python textzip_cli.py benchmark input.txt
```

### Python API

```python
from textzip import TextCompressor
from textzip_file import TextZipFile

# Compress data directly
compressor = TextCompressor()
data = b"Your text data here"
compressed = compressor.compress(data)
decompressed = compressor.decompress(compressed)

# Compress files
tzf = TextZipFile()
tzf.compress_file('input.txt', 'output.txt.tz')
tzf.decompress_file('output.txt.tz', 'restored.txt')

# Get compression statistics
stats = tzf.get_compression_stats('input.txt', 'output.txt.tz')
print("Compression ratio: {:.2f}%".format(stats['compression_ratio'] * 100))
print("Space savings: {:.2f}%".format(stats['space_savings_percent']))
```

## Performance

Based on benchmark results with various text types:

| Text Type | Original Size | TextZip Size | Compression Ratio | Space Savings |
|-----------|--------------|--------------|-------------------|---------------|
| Repetitive Text | 41.99 KB | 417 B | 0.97% | 99.03% |
| JSON Data | 39.55 KB | 1.08 KB | 2.73% | 97.27% |
| Log File | 73.24 KB | 1.35 KB | 1.84% | 98.16% |
| Natural Text | 33.89 KB | 1.34 KB | 3.95% | 96.05% |
| Source Code | 23.24 KB | 1019 B | 4.28% | 95.72% |

**Overall Average: 97.56% space savings**

### Comparison with Standard ZIP (DEFLATE)

While TextZip achieves excellent compression ratios, standard ZIP/DEFLATE is more optimized for general-purpose compression:

- **TextZip strengths**: Excellent for highly repetitive text, simple implementation, educational value
- **DEFLATE strengths**: Faster compression/decompression, better general-purpose compression, industry standard

TextZip is best suited for:
- Highly repetitive text files
- Log files with repeated patterns
- Educational purposes to understand compression algorithms
- Specialized use cases where the multi-stage pipeline excels

## File Format

TextZip compressed files use the `.tz` extension and include a header with:

- Magic number: `TZIP` (4 bytes)
- Version: 1 (1 byte)
- Original size (8 bytes)
- BWT primary index (4 bytes)
- RLE data length (4 bytes)
- Huffman code table (variable size)
- Compressed data (variable size)

## Testing

Run the comprehensive test suite:

```bash
# Run all unit tests
python test_textzip.py

# Run benchmarks
python benchmark.py
```

All 26 tests cover:
- Individual compression stages (BWT, MTF, RLE, Huffman)
- Full compression pipeline
- Edge cases (empty data, single character, binary data)
- File I/O operations
- Round-trip compression/decompression

## Project Structure

```
.
├── textzip.py          # Core compression algorithm
├── textzip_file.py     # File I/O and ZIP integration
├── textzip_cli.py      # Command-line interface
├── test_textzip.py     # Test suite
├── benchmark.py        # Benchmarking tool
└── README.md           # This file
```

## Technical Details

### Burrows-Wheeler Transform (BWT)
- Uses suffix array for efficient transformation
- Adds end-of-block marker for reversibility
- Groups similar characters together for better compression

### Move-to-Front (MTF)
- Maintains a symbol table of all 256 possible bytes
- Moves accessed symbols to front of table
- Produces many zeros for repeated characters

### Run-Length Encoding (RLE)
- Optimized for MTF output (many zeros)
- Encodes runs of zeros as: `0, count`
- Non-zero bytes stored as-is

### Huffman Coding
- Builds frequency table from RLE output
- Constructs optimal prefix-free code tree
- Stores code table in file header for decompression

## Limitations

- **Speed**: Slower than DEFLATE due to BWT computation
- **Small files**: Header overhead makes it less efficient for very small files
- **Binary data**: Optimized for text; binary data may not compress as well
- **Memory**: BWT requires memory proportional to input size

## Future Improvements

Potential enhancements:
- Block-based BWT for large files
- Optimized suffix array construction (SA-IS algorithm)
- Parallel compression for multi-core systems
- Adaptive block sizes based on input characteristics
- Better integration with ZIP format (custom compression method)

## License

MIT License - Feel free to use and modify as needed.

## Author

Created as a demonstration of text compression algorithms combining BWT, MTF, RLE, and Huffman coding.

## References

- Burrows, M. and Wheeler, D.J. (1994). "A block-sorting lossless data compression algorithm"
- Huffman, D.A. (1952). "A Method for the Construction of Minimum-Redundancy Codes"
- Bentley et al. (1986). "A locally adaptive data compression scheme"
