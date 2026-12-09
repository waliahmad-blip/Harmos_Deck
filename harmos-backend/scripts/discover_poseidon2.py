#!/usr/bin/env python3
"""
Poseidon2 Implementation Discovery Tool
Finds and analyzes existing Poseidon2 implementations in KUN
"""

import sys
import os
import importlib.util

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

def discover_poseidon2_implementations():
    """Discover all Poseidon2 implementations in the codebase"""
    print("=== Discovering Poseidon2 Implementations ===")
    
    # Common locations to search
    search_paths = [
        "src/harmos/lib/kun",
        "src/harmos/lib/kun/crypto",
        "src/harmos/lib/kun/hash",
        "src/harmos/lib/kun/primitives"
    ]
    
    poseidon_files = []
    for root_path in search_paths:
        if os.path.exists(root_path):
            for root, dirs, files in os.walk(root_path):
                for file in files:
                    if "poseidon" in file.lower() and file.endswith(('.py', '.rs')):
                        full_path = os.path.join(root, file)
                        poseidon_files.append(full_path)
                        print(f"Found: {full_path}")
    
    if not poseidon_files:
        print("No Poseidon2 files found - checking for general hash files...")
        # Look for any hash-related files
        for root_path in search_paths:
            if os.path.exists(root_path):
                for root, dirs, files in os.walk(root_path):
                    for file in files:
                        if any(term in file.lower() for term in ['hash', 'crypto', 'field']):
                            if file.endswith('.py'):
                                full_path = os.path.join(root, file)
                                print(f"Potential hash file: {full_path}")
    
    return poseidon_files

def analyze_import_structure():
    """Analyze the import structure to understand hash usage"""
    print("\\n=== Analyzing Import Structure ===")
    
    # Look at test files to understand hash usage
    test_files = []
    if os.path.exists("tests"):
        for root, dirs, files in os.walk("tests"):
            for file in files:
                if "hash" in file.lower() or "poseidon" in file.lower():
                    test_files.append(os.path.join(root, file))
                    print(f"Test file related to hash: {os.path.join(root, file)}")
    
    return test_files

if __name__ == "__main__":
    poseidon_files = discover_poseidon2_implementations()
    test_files = analyze_import_structure()
    
    print(f"\\nSummary:")
    print(f"- Found {len(poseidon_files)} Poseidon2 files")
    print(f"- Found {len(test_files)} hash-related test files")
    print("- Next step: detailed analysis of actual execution paths")
