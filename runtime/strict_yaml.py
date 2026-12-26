# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""YAML loading for every file that affects a decision: safe types only, and no duplicate keys.

YAML 1.2 requires unique mapping keys, but PyYAML keeps the last definition without a word, so an edit to the
first one is lost. The check runs on the parsed nodes, before they become a dict, at every depth, whether the
repeated definitions are identical or different.

Merge policy: a key written in a mapping may override one that arrives through ``<<``, as YAML defines it. The same
key written twice, ``<<`` included, is a duplicate; merge several mappings with ``<<: [*a, *b]``.
"""
from pathlib import Path

import yaml

_MERGE = 'tag:yaml.org,2002:merge'


class DuplicateKeyError(yaml.YAMLError, ValueError):
    """The same key is defined more than once in one mapping."""


class _StrictLoader(yaml.SafeLoader):
    source = '<yaml>'

    def compose_mapping_node(self, anchor):
        node = super().compose_mapping_node(anchor)
        first = {}
        for key_node, _ in node.value:
            try:
                # Compare what the dict would compare: 1 and 0x1, or yes and true, are the same key.
                key = '<<' if key_node.tag == _MERGE else yaml.constructor.SafeConstructor().construct_object(key_node, deep=True)
                hash(key)
            except (yaml.constructor.ConstructorError, TypeError):
                continue                       # not a usable key: the constructor reports it with its own message
            if key in first:
                raise DuplicateKeyError(f'{self.source}: duplicate key {key!r} at {_where(key_node)}; first defined at {_where(first[key])}')
            first[key] = key_node
        return node


def _where(node):
    return f'line {node.start_mark.line + 1}, column {node.start_mark.column + 1}'


def load(content, source='<yaml>'):
    """Load one document from text or bytes; ``source`` names it in errors."""
    loader = _StrictLoader(content)
    loader.source = str(source)
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


def load_file(path):
    return load(Path(path).read_text(encoding='utf-8'), path)
