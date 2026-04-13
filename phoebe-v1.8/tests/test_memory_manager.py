"""
tests/test_memory_manager.py — Smoke tests for PR 2 Part A (Memory Manager)

Verifies:
- MemoryEntry serialization/deserialization
- Privacy partitioning and character budget truncation
- Fallback to LocalJSONMemoryStore when no client is provided
- origin_correlation_id persistence
- TTL expiration logic
"""

import unittest
import os
import json
import tempfile
import shutil
from datetime import datetime, timedelta, timezone

from memory.memory_manager import MemoryManager, MemoryEntry, LocalJSONMemoryStore


class TestMemoryManager(unittest.TestCase):
    def setUp(self):
        # Create a temp directory for the fallback JSON
        self.test_dir = tempfile.mkdtemp()
        self.json_path = os.path.join(self.test_dir, "test_memory.json")
        
        # Initialize manager with NO chroma client -> forces local fallback
        # Set a small private char budget for testing truncation
        self.manager = MemoryManager(
            chroma_client=None,
            collection_name="test_collection",
            fallback_json_path=self.json_path,
            private_char_budget=50  # Very small budget
        )

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_store_and_retrieve_private_budget(self):
        """Test that private memories are truncated to fit the budget."""
        # 1. Store a long private memory (exceeds 50 chars)
        long_secret = "This is a very long secret that definitely exceeds fifty characters."
        self.manager.store(
            content=long_secret,
            kind="fact",
            privacy="private",
            origin_correlation_id="req-123"
        )

        # 2. Retrieve
        result = self.manager.retrieve("secret", limit=1)
        private_texts = result["private"]

        # 3. Verify truncation
        self.assertEqual(len(private_texts), 1)
        retrieved_text = private_texts[0]
        self.assertLessEqual(len(retrieved_text), 50)
        self.assertTrue(long_secret.startswith(retrieved_text))
        self.assertNotEqual(retrieved_text, long_secret) # Must be truncated

    def test_persistence_resurrects_fields(self):
        """Test that JSON fallback persists all fields correctly."""
        # 1. Store memory
        entry = self.manager.store(
            content="Persistent memory",
            kind="preference",
            privacy="public",
            origin_correlation_id="corr-999",
            source="user"
        )
        mem_id = entry.id

        # 2. Kill manager and reload from disk
        new_manager = MemoryManager(
            chroma_client=None,
            fallback_json_path=self.json_path
        )
        
        # 3. Retrieve and simple-search (naive fallback search)
        # fallback query is just "contains" or token match
        results = new_manager.retrieve("Persistent", limit=1)
        found = results["raw"][0]

        self.assertEqual(found.id, mem_id)
        self.assertEqual(found.origin_correlation_id, "corr-999")
        self.assertEqual(found.kind, "preference")
        self.assertEqual(found.privacy, "public")

    def test_ttl_expiration(self):
        """Test that expired memories are not returned."""
        # 1. Store a memory that expires in 1 second
        # (We manually mock the expiry time to be in the past to be robust)
        short_lived = self.manager.store(
            content="I am short lived",
            kind="fact",
            ttl_minutes=-1 # Expired 1 min ago
        )

        # 2. Store a permanent memory
        self.manager.store(content="I am eternal", kind="fact")

        # 3. Retrieve
        result = self.manager.retrieve("I am", limit=10)
        contents = [m.content for m in result["raw"]]

        self.assertIn("I am eternal", contents)
        self.assertNotIn("I am short lived", contents)

    def test_partitioning(self):
        """Test that public and private memories are split correctly."""
        self.manager.store("Public info", kind="fact", privacy="public")
        self.manager.store("Private info", kind="fact", privacy="private")

        res = self.manager.retrieve("info")
        
        self.assertIn("Public info", res["public"])
        self.assertIn("Private info", res["private"])
        
        # Verify Context for Governance
        context_items = res["memory_context"]
        self.assertEqual(len(context_items), 2)
        
        private_items = [c for c in context_items if c["private"]]
        self.assertEqual(len(private_items), 1)
        self.assertEqual(private_items[0]["content"], "Private info")

if __name__ == '__main__':
    unittest.main()
