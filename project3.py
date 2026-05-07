#!/usr/bin/env python3
import sys
import os

MAGIC = b'4348PRJ3'
BLOCK_SIZE = 512
T = 10
MAX_KEYS = 2 * T - 1   # 19
MAX_CHILDREN = 2 * T   # 20

# Node byte offsets
_OFF_BLOCK_ID  = 0
_OFF_PARENT    = 8
_OFF_NUM_KEYS  = 16
_OFF_KEYS      = 24
_OFF_VALUES    = 176   # 24 + 19*8
_OFF_CHILDREN  = 328   # 176 + 19*8


def _i2b(n):
    return n.to_bytes(8, 'big')


def _b2i(b):
    return int.from_bytes(b, 'big')


def _new_node(block_id, parent_id=0):
    return {
        'block_id':  block_id,
        'parent_id': parent_id,
        'num_keys':  0,
        'keys':      [0] * MAX_KEYS,
        'values':    [0] * MAX_KEYS,
        'children':  [0] * MAX_CHILDREN,
    }


def _load_node(f, block_id):
    f.seek(block_id * BLOCK_SIZE)
    d = f.read(BLOCK_SIZE)
    return {
        'block_id':  _b2i(d[0:8]),
        'parent_id': _b2i(d[8:16]),
        'num_keys':  _b2i(d[16:24]),
        'keys':      [_b2i(d[_OFF_KEYS    + i*8 : _OFF_KEYS    + i*8 + 8]) for i in range(MAX_KEYS)],
        'values':    [_b2i(d[_OFF_VALUES  + i*8 : _OFF_VALUES  + i*8 + 8]) for i in range(MAX_KEYS)],
        'children':  [_b2i(d[_OFF_CHILDREN+ i*8 : _OFF_CHILDREN+ i*8 + 8]) for i in range(MAX_CHILDREN)],
    }


def _write_node(f, node):
    d = bytearray(BLOCK_SIZE)
    d[0:8]   = _i2b(node['block_id'])
    d[8:16]  = _i2b(node['parent_id'])
    d[16:24] = _i2b(node['num_keys'])
    for i in range(MAX_KEYS):
        d[_OFF_KEYS   + i*8 : _OFF_KEYS   + i*8 + 8] = _i2b(node['keys'][i])
    for i in range(MAX_KEYS):
        d[_OFF_VALUES + i*8 : _OFF_VALUES + i*8 + 8] = _i2b(node['values'][i])
    for i in range(MAX_CHILDREN):
        d[_OFF_CHILDREN + i*8 : _OFF_CHILDREN + i*8 + 8] = _i2b(node['children'][i])
    f.seek(node['block_id'] * BLOCK_SIZE)
    f.write(bytes(d))


def _read_header(f):
    f.seek(0)
    d = f.read(BLOCK_SIZE)
    return d[0:8], _b2i(d[8:16]), _b2i(d[16:24])


def _write_header(f, root_id, next_block_id):
    d = bytearray(BLOCK_SIZE)
    d[0:8]   = MAGIC
    d[8:16]  = _i2b(root_id)
    d[16:24] = _i2b(next_block_id)
    f.seek(0)
    f.write(bytes(d))


def _is_leaf(node):
    return node['children'][0] == 0


def _open_index(filename):
    if not os.path.exists(filename):
        print(f"Error: '{filename}' does not exist")
        sys.exit(1)
    try:
        f = open(filename, 'r+b')
    except OSError as e:
        print(f"Error: cannot open '{filename}': {e}")
        sys.exit(1)
    magic, root_id, next_block_id = _read_header(f)
    if magic != MAGIC:
        f.close()
        print(f"Error: '{filename}' is not a valid index file")
        sys.exit(1)
    return f, root_id, next_block_id


def _split_child(f, parent, child_idx, next_block_id):
    child = _load_node(f, parent['children'][child_idx])
    sibling = _new_node(next_block_id, parent_id=parent['block_id'])
    next_block_id += 1

    mid = T - 1  # 9

    sibling['num_keys'] = MAX_KEYS - mid - 1  # 9
    for i in range(sibling['num_keys']):
        sibling['keys'][i]   = child['keys'][mid + 1 + i]
        sibling['values'][i] = child['values'][mid + 1 + i]

    if not _is_leaf(child):
        for i in range(sibling['num_keys'] + 1):
            sibling['children'][i] = child['children'][mid + 1 + i]

    median_key = child['keys'][mid]
    median_val = child['values'][mid]

    child['num_keys'] = mid
    for i in range(mid, MAX_KEYS):
        child['keys'][i]   = 0
        child['values'][i] = 0
    for i in range(mid + 1, MAX_CHILDREN):
        child['children'][i] = 0

    for i in range(parent['num_keys'], child_idx, -1):
        parent['keys'][i]   = parent['keys'][i - 1]
        parent['values'][i] = parent['values'][i - 1]
    parent['keys'][child_idx]   = median_key
    parent['values'][child_idx] = median_val

    for i in range(parent['num_keys'] + 1, child_idx + 1, -1):
        parent['children'][i] = parent['children'][i - 1]
    parent['children'][child_idx + 1] = sibling['block_id']
    parent['num_keys'] += 1

    _write_node(f, child)
    _write_node(f, sibling)

    sibling_block_id  = sibling['block_id']
    sibling_children  = list(sibling['children'][:sibling['num_keys'] + 1])
    del child, sibling

    for gc_id in sibling_children:
        if gc_id != 0:
            gc = _load_node(f, gc_id)
            gc['parent_id'] = sibling_block_id
            _write_node(f, gc)
            del gc

    return next_block_id


def _btree_insert(f, root_id, next_block_id, key, value):
    if root_id == 0:
        node = _new_node(next_block_id)
        next_block_id += 1
        node['keys'][0]   = key
        node['values'][0] = value
        node['num_keys']  = 1
        _write_node(f, node)
        return node['block_id'], next_block_id

    root = _load_node(f, root_id)

    if root['num_keys'] == MAX_KEYS:
        new_root = _new_node(next_block_id)
        next_block_id += 1
        new_root['children'][0] = root_id
        root['parent_id'] = new_root['block_id']
        _write_node(f, root)
        del root
        next_block_id = _split_child(f, new_root, 0, next_block_id)
        root_id = new_root['block_id']
        _write_node(f, new_root)
        del new_root
    else:
        del root

    current_id = root_id

    while True:
        node = _load_node(f, current_id)

        if _is_leaf(node):
            for i in range(node['num_keys']):
                if node['keys'][i] == key:
                    node['values'][i] = value
                    _write_node(f, node)
                    return root_id, next_block_id
            i = node['num_keys'] - 1
            while i >= 0 and key < node['keys'][i]:
                node['keys'][i + 1]   = node['keys'][i]
                node['values'][i + 1] = node['values'][i]
                i -= 1
            node['keys'][i + 1]   = key
            node['values'][i + 1] = value
            node['num_keys'] += 1
            _write_node(f, node)
            break

        i = 0
        while i < node['num_keys'] and key > node['keys'][i]:
            i += 1

        if i < node['num_keys'] and node['keys'][i] == key:
            node['values'][i] = value
            _write_node(f, node)
            break

        child_id = node['children'][i]
        child = _load_node(f, child_id)

        if child['num_keys'] == MAX_KEYS:
            del child
            next_block_id = _split_child(f, node, i, next_block_id)
            _write_node(f, node)
            if key > node['keys'][i]:
                current_id = node['children'][i + 1]
            elif key == node['keys'][i]:
                node['values'][i] = value
                _write_node(f, node)
                break
            else:
                current_id = node['children'][i]
        else:
            del child
            current_id = child_id

        del node

    return root_id, next_block_id


def _btree_search(f, root_id, key):
    if root_id == 0:
        return None
    current_id = root_id
    while True:
        node = _load_node(f, current_id)
        i = 0
        while i < node['num_keys'] and key > node['keys'][i]:
            i += 1
        if i < node['num_keys'] and node['keys'][i] == key:
            return key, node['values'][i]
        if _is_leaf(node):
            return None
        current_id = node['children'][i]


def _btree_inorder(f, root_id):
    if root_id == 0:
        return
    stack = []
    current_id = root_id
    while current_id != 0:
        stack.append((current_id, 0))
        node = _load_node(f, current_id)
        current_id = node['children'][0]
        del node

    while stack:
        block_id, key_idx = stack[-1]
        node = _load_node(f, block_id)
        if key_idx < node['num_keys']:
            yield node['keys'][key_idx], node['values'][key_idx]
            stack[-1] = (block_id, key_idx + 1)
            right_child = node['children'][key_idx + 1]
            del node
            if right_child != 0:
                current_id = right_child
                while current_id != 0:
                    stack.append((current_id, 0))
                    node = _load_node(f, current_id)
                    current_id = node['children'][0]
                    del node
        else:
            stack.pop()
            del node


def cmd_create(args):
    if len(args) < 1:
        print("Error: create requires a filename")
        sys.exit(1)
    filename = args[0]
    if os.path.exists(filename):
        print(f"Error: '{filename}' already exists")
        sys.exit(1)
    try:
        with open(filename, 'wb') as f:
            d = bytearray(BLOCK_SIZE)
            d[0:8]   = MAGIC
            d[8:16]  = _i2b(0)
            d[16:24] = _i2b(1)
            f.write(bytes(d))
    except OSError as e:
        print(f"Error: cannot create '{filename}': {e}")
        sys.exit(1)


def cmd_insert(args):
    if len(args) < 3:
        print("Error: insert requires filename, key, and value")
        sys.exit(1)
    filename = args[0]
    try:
        key = int(args[1])
        val = int(args[2])
    except ValueError:
        print("Error: key and value must be integers")
        sys.exit(1)
    f, root_id, next_block_id = _open_index(filename)
    try:
        root_id, next_block_id = _btree_insert(f, root_id, next_block_id, key, val)
        _write_header(f, root_id, next_block_id)
    finally:
        f.close()


def cmd_search(args):
    if len(args) < 2:
        print("Error: search requires filename and key")
        sys.exit(1)
    filename = args[0]
    try:
        key = int(args[1])
    except ValueError:
        print("Error: key must be an integer")
        sys.exit(1)
    f, root_id, _ = _open_index(filename)
    try:
        result = _btree_search(f, root_id, key)
    finally:
        f.close()
    if result is None:
        print(f"Error: key {key} not found")
    else:
        print(f"{result[0]},{result[1]}")


def cmd_load(args):
    if len(args) < 2:
        print("Error: load requires filename and csv file")
        sys.exit(1)
    filename  = args[0]
    csv_file  = args[1]
    if not os.path.exists(csv_file):
        print(f"Error: '{csv_file}' does not exist")
        sys.exit(1)
    f, root_id, next_block_id = _open_index(filename)
    try:
        with open(csv_file, 'r') as cf:
            for lineno, line in enumerate(cf, 1):
                line = line.strip()
                if not line:
                    continue
                parts = line.split(',')
                if len(parts) != 2:
                    print(f"Error: malformed CSV on line {lineno}: '{line}'")
                    sys.exit(1)
                try:
                    key = int(parts[0].strip())
                    val = int(parts[1].strip())
                except ValueError:
                    print(f"Error: non-integer values on line {lineno}: '{line}'")
                    sys.exit(1)
                root_id, next_block_id = _btree_insert(f, root_id, next_block_id, key, val)
        _write_header(f, root_id, next_block_id)
    finally:
        f.close()


def cmd_print(args):
    if len(args) < 1:
        print("Error: print requires a filename")
        sys.exit(1)
    filename = args[0]
    f, root_id, _ = _open_index(filename)
    try:
        found = False
        for key, val in _btree_inorder(f, root_id):
            print(f"{key},{val}")
            found = True
        if not found:
            print("(empty index)")
    finally:
        f.close()


def cmd_extract(args):
    if len(args) < 2:
        print("Error: extract requires filename and output file")
        sys.exit(1)
    filename   = args[0]
    output     = args[1]
    if os.path.exists(output):
        print(f"Error: '{output}' already exists")
        sys.exit(1)
    f, root_id, _ = _open_index(filename)
    try:
        with open(output, 'w') as out:
            for key, val in _btree_inorder(f, root_id):
                out.write(f"{key},{val}\n")
    finally:
        f.close()


COMMANDS = {
    'create':  cmd_create,
    'insert':  cmd_insert,
    'search':  cmd_search,
    'load':    cmd_load,
    'print':   cmd_print,
    'extract': cmd_extract,
}


def main():
    if len(sys.argv) < 2:
        print("Usage: project3.py <command> [args...]")
        print("Commands: create, insert, search, load, print, extract")
        sys.exit(1)
    cmd = sys.argv[1].lower()
    if cmd not in COMMANDS:
        print(f"Error: unknown command '{cmd}'")
        print("Commands: create, insert, search, load, print, extract")
        sys.exit(1)
    COMMANDS[cmd](sys.argv[2:])


if __name__ == '__main__':
    main()
