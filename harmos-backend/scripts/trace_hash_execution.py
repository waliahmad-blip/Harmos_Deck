#!/usr/bin/env python3
"""
Hash Execution Tracer
Traces actual hash execution to resolve base/extension field ambiguity
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

def trace_actual_execution():
    """Trace actual hash execution through KUN components"""
    print("=== Tracing Actual Hash Execution ===")
    
    # Try to import known KUN components that might use hashes
    components_to_check = [
        "harmos.lib.kun.fri.verifier",
        "harmos.lib.kun.merkle.tree",
        "harmos.lib.kun.proof_agg.aggregator",
        "harmos.lib.kun.batch_verify.verifier",
        "harmos.lib.kun.recursion"
    ]
    
    found_components = []
    for component in components_to_check:
        try:
            # Try importing the component
            importlib.import_module(component)
            found_components.append(component)
            print(f"✓ Successfully imported: {component}")
        except ImportError as e:
            print(f"⚠️  Could not import {component}: {e}")
        except Exception as e:
            print(f"⚠️  Error importing {component}: {e}")
    
    # Look for hash usage in existing tests
    print("\\n=== Checking Test Files for Hash Usage ===")
    if os.path.exists("tests"):
        hash_related_tests = []
        for root, dirs, files in os.walk("tests"):
            for file in files:
                if file.startswith("test_kun") and file.endswith(".py"):
                    filepath = os.path.join(root, file)
                    try:
                        with open(filepath, 'r') as f:
                            content = f.read()
                            if any(hash_term in content.lower() for hash_term in ['poseidon', 'hash', 'sha256', 'blake']):
                                hash_related_tests.append(filepath)
                                print(f"Hash-related test: {filepath}")
                    except Exception as e:
                        print(f"Error reading {filepath}: {e}")
    
    return {
        "found_components": found_components,
        "hash_related_tests": hash_related_tests
    }

def create_execution_report():
    """Create a report of hash execution findings"""
    print("\\n=== Creating Execution Report ===")
    
    report = {
        "timestamp": str(datetime.datetime.now()) if 'datetime' in sys.modules else "N/A",
        "methodology": "Trace actual hash execution through KUN components",
        "findings": [],
        "recommendations": []
    }
    
    # This would be populated with actual findings
    report["findings"].append("Need to examine actual KUN proof generation and verification")
    report["findings"].append("Check challenge derivation in FRI protocol")
    report["findings"].append("Verify Merkle tree construction and authentication")
    
    report["recommendations"].append("Implement trace logging in hash components")
    report["recommendations"].append("Create minimal reproduction case")
    report["recommendations"].append("Compare base-field vs extension-field performance")
    
    return report

if __name__ == "__main__":
    import datetime
    import importlib
    
    result = trace_actual_execution()
    report = create_execution_report()
    
    print(f"\\nExecution Trace Report:")
    print(f"Components found: {len(result['found_components'])}")
    print(f"Hash-related tests: {len(result['hash_related_tests'])}")
    print(f"Recommendations: {len(report['recommendations'])}")
    
    # Save report
    import json
    with open("hash_execution_trace_report.json", "w") as f:
        json.dump(report, f, indent=2)
    print("\\nReport saved to hash_execution_trace_report.json")
