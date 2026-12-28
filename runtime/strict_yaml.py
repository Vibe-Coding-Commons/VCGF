# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""YAML loading for every file that affects a decision: safe types only, and no duplicate keys.

YAML 1.2 requires unique mapping keys, but PyYAML keeps the last definition without a word, so an edit to the
first one is lost. The check runs on the parsed nodes, before they become a dict, at every depth, whether the
repeated definitions are identical or different. Keys are compared as the dict would compare them after PyYAML has
resolved them: ``1`` and ``0x1`` are one key, ``yes`` and ``true`` too, and ``!!value a`` is the text ``a``.

Merge policy: a key written in a mapping may override one that arrives through ``<<``, as YAML defines it. The same
key written twice, ``<<`` included, is a duplicate; merge several mappings with ``<<: [*a, *b]``. A quoted ``"<<"`` is
an ordinary text key.
"""
from pathlib import Path

import yaml

_TAG = 'tag:yaml.org,2002:'
_MERGE = object()  # the merge directive is not the text '<<'


class DuplicateKeyError(yaml.YAMLError, ValueError):
    """The same key is defined more than once in one mapping."""


def _key(node):
    if node.tag == _TAG + 'merge':
        return _MERGE
    if isinstance(node, yaml.nodes.ScalarNode) and node.tag in (_TAG + 'str', _TAG + 'value'):
        return node.value  # the constructor turns a value tag into text only while it builds the dict
    return yaml.constructor.SafeConstructor().construct_object(node, deep=True)


def _pairs(node):
    """The entries whose keys must differ: those of a mapping, or of an ordered map, which is a list of one-key mappings."""
    if isinstance(node, yaml.nodes.MappingNode):
        return node.value
    return [pair for item in node.value if isinstance(item, yaml.nodes.MappingNode) for pair in item.value] if node.tag == _TAG + 'omap' else []


def _keys(collection):
    """Yield (key node, whether the key is written at this place). A node that an alias repeats starts before it."""
    position = collection.start_mark.index
    for key, value in _pairs(collection):
        yield key, key.start_mark.index >= position
        for node in (key, value):
            if node.start_mark.index >= position:
                position = node.end_mark.index


def _where(node, here):
    place = f'line {node.start_mark.line + 1}, column {node.start_mark.column + 1}'
    return place if here else f'an alias of {place}'


def _reject_duplicates(root, source):
    # A loop, not recursion: the check must not lower the nesting depth that PyYAML accepts.
    pending, seen = [root], set()
    while pending:
        node = pending.pop()
        if id(node) in seen or isinstance(node, yaml.nodes.ScalarNode):
            continue
        seen.add(id(node))
        first = {}
        for key_node, here in _keys(node):
            try:
                key = _key(key_node)
                hash(key)
            except (yaml.constructor.ConstructorError, TypeError):
                continue  # not a usable key: the constructor reports it with its own message
            if key in first:
                raise DuplicateKeyError(f'{source}: duplicate key {"<<" if key is _MERGE else key!r} at {_where(key_node, here)}; first defined at {_where(*first[key])}')
            first[key] = key_node, here
        if isinstance(node, yaml.nodes.SequenceNode):
            pending.extend(reversed(node.value))
        else:
            pending.extend(child for pair in reversed(node.value) for child in reversed(pair))


def load(content, source='<yaml>'):
    """Load one document from text or bytes; ``source`` names it in errors."""
    loader = yaml.SafeLoader(content)
    try:
        node = loader.get_single_node()
        if node is None:
            return None
        _reject_duplicates(node, str(source))
        return loader.construct_document(node)
    finally:
        loader.dispose()


def load_file(path):
    return load(Path(path).read_text(encoding='utf-8'), path)
