# Project3_CS4348

B-Tree index file manager for CS4348 Operating Systems Concepts, Spring 2026.

## Files

| File | Description |
|------|-------------|
| `project3.py` | Main program - all B-Tree logic in a single file |
| `devlog.md` | Development log with session-by-session notes |
| `README.md` | This file |

## How It Works

The program creates and manages binary index files containing a B-Tree. Each file is divided into 512-byte blocks. Block 0 is the header; every subsequent block holds one B-Tree node. All integers are stored as 8-byte big-endian values. The magic number `4348PRJ3` at the start of every index file identifies it as valid.

**B-Tree parameters:**
- Minimal degree: 10
- Keys per node: up to 19
- Child pointers per node: up to 20
- At most 3 nodes held in memory at any time

## Commands

All commands follow the pattern:

```
python project3.py <command> [arguments]
```

| Command | Arguments | Description |
|---------|-----------|-------------|
| `create` | `<index_file>` | Create a new, empty index file |
| `insert` | `<index_file> <key> <value>` | Insert a key/value pair (integers) |
| `search` | `<index_file> <key>` | Search for a key; prints the pair if found |
| `load` | `<index_file> <csv_file>` | Bulk-insert all key,value pairs from a CSV file |
| `print` | `<index_file>` | Print every key/value pair in sorted order |
| `extract` | `<index_file> <output_csv>` | Save all key/value pairs to a CSV file |

### Examples

```bash
# Create a new index
python project3.py create test.idx

# Insert key/value pairs
python project3.py insert test.idx 15 100
python project3.py insert test.idx 3 42
python project3.py insert test.idx 99 7

# Search for a key
python project3.py search test.idx 15
# Output: 15,100

python project3.py search test.idx 50
# Output: Error: key 50 not found

# Bulk load from CSV (each line: key,value)
python project3.py load test.idx input.csv

# Print all entries in sorted order
python project3.py print test.idx

# Extract all entries to a CSV file
python project3.py extract test.idx output.csv
```

## How to Run

**Requirements:** Python 3.6 or later (uses f-strings and `int.to_bytes`).

```bash
python project3.py <command> [args]
```

On systems where `python3` is the explicit command:

```bash
python3 project3.py <command> [args]
```

**Error handling:** The program exits with an error message (and a non-zero exit code) for all invalid inputs: missing files, wrong magic number, files that already exist when they should not, non-integer keys/values, and malformed CSV lines.

## Index File Format

```
Block 0 (Header, 512 bytes):
  [0:8]    Magic number "4348PRJ3"
  [8:16]   Root node block ID (0 if tree is empty)
  [16:24]  Next available block ID
  [24:511] Unused

Block N (Node, 512 bytes):
  [0:8]    Block ID of this node
  [8:16]   Block ID of parent (0 if root)
  [16:24]  Number of keys currently stored
  [24:176] Keys array (19 x 8 bytes)
  [176:328] Values array (19 x 8 bytes)
  [328:488] Child pointer array (20 x 8 bytes, 0 = no child)
  [488:511] Unused
```
