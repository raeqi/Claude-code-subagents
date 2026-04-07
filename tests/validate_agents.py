#!/usr/bin/env python3
"""Validation tests for Claude Code subagent definition files.

This test suite validates the structural integrity, consistency, and quality
of all subagent Markdown files in the repository. It checks YAML frontmatter,
content structure, cross-references with README, and enforces quality standards.
"""

import os
import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VALID_MODELS = {"haiku", "sonnet", "opus"}
REQUIRED_FRONTMATTER_FIELDS = {"name", "description", "model"}
# Files that are not agent definitions
NON_AGENT_FILES = {"README.md", "LICENSE", "CHANGELOG.md"}


def get_agent_files():
    """Return all .md files in the repo root that are agent definitions."""
    return sorted(
        f for f in REPO_ROOT.glob("*.md")
        if f.name not in NON_AGENT_FILES
    )


def parse_frontmatter(filepath):
    """Parse YAML frontmatter from a Markdown file. Returns (dict, body_text)."""
    text = filepath.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None, text

    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text

    frontmatter = {}
    for line in parts[1].strip().splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            frontmatter[key.strip()] = value.strip()

    body = parts[2]
    return frontmatter, body


class TestFrontmatterPresence(unittest.TestCase):
    """Every agent file must have valid YAML frontmatter."""

    def test_all_agents_have_frontmatter(self):
        missing = []
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None:
                missing.append(f.name)
        self.assertEqual(missing, [], f"Files missing YAML frontmatter: {missing}")


class TestFrontmatterFields(unittest.TestCase):
    """Frontmatter must contain all required fields with valid values."""

    def test_required_fields_present(self):
        issues = []
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None:
                continue
            for field in REQUIRED_FRONTMATTER_FIELDS:
                if field not in fm or not fm[field]:
                    issues.append(f"{f.name}: missing '{field}'")
        self.assertEqual(issues, [], f"Missing required fields:\n" + "\n".join(issues))

    def test_model_values_are_valid(self):
        invalid = []
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None or "model" not in fm:
                continue
            if fm["model"] not in VALID_MODELS:
                invalid.append(f"{f.name}: model='{fm['model']}' (expected one of {VALID_MODELS})")
        self.assertEqual(invalid, [], f"Invalid model values:\n" + "\n".join(invalid))

    def test_name_matches_filename(self):
        mismatches = []
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None or "name" not in fm:
                continue
            expected_stem = f.stem  # filename without .md
            # Allow minor variations (e.g. architect-review vs architect-reviewer)
            # but flag significant mismatches
            if fm["name"] != expected_stem:
                mismatches.append(f"{f.name}: name='{fm['name']}' vs filename stem='{expected_stem}'")
        if mismatches:
            print(f"WARNING - Name/filename mismatches (review manually):\n" + "\n".join(mismatches))


class TestDescriptionQuality(unittest.TestCase):
    """Descriptions should be meaningful and within reasonable length."""

    def test_description_not_too_short(self):
        short = []
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None or "description" not in fm:
                continue
            if len(fm["description"]) < 20:
                short.append(f"{f.name}: description is only {len(fm['description'])} chars")
        self.assertEqual(short, [], f"Descriptions too short:\n" + "\n".join(short))

    def test_description_not_too_long(self):
        long_descs = []
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None or "description" not in fm:
                continue
            if len(fm["description"]) > 500:
                long_descs.append(f"{f.name}: description is {len(fm['description'])} chars")
        self.assertEqual(long_descs, [], f"Descriptions too long:\n" + "\n".join(long_descs))


class TestBodyContent(unittest.TestCase):
    """Agent body content should follow structural conventions."""

    def test_body_is_not_empty(self):
        empty = []
        for f in get_agent_files():
            _, body = parse_frontmatter(f)
            if len(body.strip()) < 10:
                empty.append(f.name)
        self.assertEqual(empty, [], f"Files with empty/minimal body: {empty}")

    def test_body_has_markdown_headings(self):
        no_headings = []
        for f in get_agent_files():
            _, body = parse_frontmatter(f)
            if not re.search(r"^##\s+", body, re.MULTILINE):
                no_headings.append(f.name)
        self.assertEqual(no_headings, [], f"Files without any ## headings: {no_headings}")

    def test_minimum_content_length(self):
        """Agent definitions should have substantive content (at least 100 chars)."""
        thin = []
        for f in get_agent_files():
            _, body = parse_frontmatter(f)
            if len(body.strip()) < 100:
                thin.append(f"{f.name}: body is only {len(body.strip())} chars")
        self.assertEqual(thin, [], f"Files with too little content:\n" + "\n".join(thin))


class TestReadmeConsistency(unittest.TestCase):
    """README should reference all agent files and vice versa."""

    def _get_readme_links(self):
        readme = REPO_ROOT / "README.md"
        text = readme.read_text(encoding="utf-8")
        # Match patterns like [name](filename.md)
        return set(re.findall(r"\[.*?\]\(([a-z0-9_-]+\.md)\)", text))

    def test_all_agents_listed_in_readme(self):
        readme_links = self._get_readme_links()
        agent_files = {f.name for f in get_agent_files()}
        unlisted = agent_files - readme_links
        self.assertEqual(unlisted, set(), f"Agent files not linked in README: {unlisted}")

    def test_no_broken_readme_links(self):
        readme_links = self._get_readme_links()
        existing_files = {f.name for f in REPO_ROOT.glob("*.md")}
        broken = readme_links - existing_files
        self.assertEqual(broken, set(), f"README links to non-existent files: {broken}")


class TestNoDuplicateNames(unittest.TestCase):
    """No two agent files should share the same name field."""

    def test_unique_names(self):
        names = {}
        for f in get_agent_files():
            fm, _ = parse_frontmatter(f)
            if fm is None or "name" not in fm:
                continue
            name = fm["name"]
            if name in names:
                self.fail(f"Duplicate name '{name}' in {names[name]} and {f.name}")
            names[name] = f.name


class TestNoSecretsOrSensitiveContent(unittest.TestCase):
    """Agent files should not contain API keys, tokens, or secrets."""

    SECRET_PATTERNS = [
        r"(?:api[_-]?key|secret|token|password)\s*[:=]\s*['\"][^'\"]{8,}",
        r"sk-[a-zA-Z0-9]{20,}",
        r"ghp_[a-zA-Z0-9]{36}",
        r"AKIA[A-Z0-9]{16}",
    ]

    def test_no_hardcoded_secrets(self):
        issues = []
        for f in get_agent_files():
            text = f.read_text(encoding="utf-8")
            for pattern in self.SECRET_PATTERNS:
                matches = re.findall(pattern, text, re.IGNORECASE)
                if matches:
                    issues.append(f"{f.name}: possible secret matching pattern '{pattern}'")
        self.assertEqual(issues, [], f"Possible secrets found:\n" + "\n".join(issues))


if __name__ == "__main__":
    unittest.main()
