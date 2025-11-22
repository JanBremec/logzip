"""
Structure Analyzer - Learns log patterns from samples.

This module analyzes log lines to identify common structures (templates)
and variable fields (timestamps, IPs, numbers, etc.).
"""

import re
from collections import Counter, defaultdict
from typing import List, Dict, Tuple, Any

class LogTemplate:
    """Represents a learned log template."""
    def __init__(self, template_str: str, field_types: List[str]):
        self.template_str = template_str
        self.field_types = field_types
        self.count = 0
        self.id = 0

    def __repr__(self):
        return "Template(id={}, count={}, pattern='{}')".format(
            self.id, self.count, self.template_str
        )

class StructureAnalyzer:
    """Analyzes log structure to generate compression templates."""
    
    # Regex for common tokens
    TOKENS = [
        (r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[+-]\d{4}|Z)?', 'TIMESTAMP'),
        (r'\d{2}/\w{3}/\d{4}:\d{2}:\d{2}:\d{2} [+-]\d{4}', 'TIMESTAMP'),
        (r'\b(?:\d{1,3}\.){3}\d{1,3}\b', 'IP'),
        (r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b', 'UUID'),
        (r'"[^"]*"', 'QUOTED'),
        (r'\[[^\]]*\]', 'BRACKETED'),
        (r'\b\d+\b', 'INT'),
        (r'\b0x[0-9a-fA-F]+\b', 'HEX'),
        (r'\S+', 'WORD'),  # Fallback
    ]
    
    def __init__(self):
        self.templates = {}  # template_str -> LogTemplate
        self.next_id = 1

    def _tokenize(self, line: str) -> Tuple[str, List[str]]:
        """
        Tokenize a line into a template string and a list of field types.
        Returns (template_string, field_types)
        """
        # This is a simplified tokenizer. A robust one would be more complex.
        # We replace dynamic parts with placeholders.
        
        # We'll use a simple heuristic: split by spaces and analyze each part.
        parts = line.split()
        template_parts = []
        field_types = []
        
        for part in parts:
            token_type = 'WORD'
            # Check against patterns
            for pattern, name in self.TOKENS:
                if re.fullmatch(pattern, part):
                    token_type = name
                    break
            
            # Refine WORD: if it contains digits, treat as specific word or potential variable?
            # For now, if it's a WORD, we keep it as static text if it appears often, 
            # but here we are processing a single line.
            # To truly learn, we need to see if 'part' varies across lines.
            
            # Better approach:
            # 1. Mask known types (IP, Timestamp, Int) -> placeholders
            # 2. Keep everything else as literal text
            
            if token_type in ('TIMESTAMP', 'IP', 'UUID', 'INT', 'HEX'):
                template_parts.append('<{}>'.format(token_type))
                field_types.append(token_type)
            else:
                template_parts.append(part)
        
        return ' '.join(template_parts), field_types

    def learn(self, lines: List[str]) -> List[LogTemplate]:
        """Learn templates from a list of log lines."""
        self.templates = {}
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            template_str, field_types = self._tokenize(line)
            
            if template_str not in self.templates:
                self.templates[template_str] = LogTemplate(template_str, field_types)
            
            self.templates[template_str].count += 1
            
        # Assign IDs to most frequent templates
        sorted_templates = sorted(
            self.templates.values(), 
            key=lambda t: t.count, 
            reverse=True
        )
        
        # Keep top 255 templates (to fit ID in 1 byte)
        final_templates = []
        for i, tmpl in enumerate(sorted_templates[:255]):
            tmpl.id = i + 1
            final_templates.append(tmpl)
            
        return final_templates

if __name__ == '__main__':
    # Test
    logs = [
        '192.168.1.1 - - [01/Jan/2024:10:00:00 +0000] "GET /index.html HTTP/1.1" 200 1234',
        '192.168.1.2 - - [01/Jan/2024:10:00:01 +0000] "POST /api/login HTTP/1.1" 200 567',
        '10.0.0.1 - - [01/Jan/2024:10:00:02 +0000] "GET /image.png HTTP/1.1" 404 0',
        'System error: disk full',
    ]
    
    analyzer = StructureAnalyzer()
    templates = analyzer.learn(logs)
    
    print("Learned Templates:")
    for t in templates:
        print(t)
