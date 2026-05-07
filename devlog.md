# Project 3 Devlog - B-Tree Index File Manager

---

## Session 1 - 2026-05-07 @ 9:04 AM
### Initial Setup and Design Planning

**Thoughts so far:**
Starting fresh. Haven't touched B-Trees in a while, so I want to make sure I understand the structure before writing a single line of code. The spec is dense but clear. The big constraint here is the 3-node memory limit - that's going to shape every algorithmic decision I make. If I ignore it and just do a naive recursive implementation, I'll blow past that limit immediately on any reasonably deep tree.

**Plan for this session:**
- Read the spec carefully and annotate key constraints
- Work out the file layout math (block sizes, offsets)
- Decide on the split strategy (top-down vs bottom-up)
- Sketch the module structure
- Set up the file with constants and stubs

**Work log:**

Spent time working out the math first. With minimal degree T=10:
- Max keys per node: 2T - 1 = 19
- Max children per node: 2T = 20
- Node byte layout: 8 (block_id) + 8 (parent_id) + 8 (num_keys) + 152 (keys) + 152 (values) + 160 (children) = 488 bytes. Fits in 512 with 24 bytes unused.
- Header: 8 (magic) + 8 (root_id) + 8 (next_block_id) = 24 bytes used of 512.

For the 3-node constraint, I'm going with the top-down preemptive split approach. The idea: as we descend the tree to find an insertion point, we proactively split any full node we pass through. This means we never need to split upward. At any point during the descent, I have at most: the current node (1), the child we're about to check (2), and a new sibling during a split (3). That's exactly 3.

For search, we only ever need 1 node in memory. For traversal (print/extract), I'll use an iterative in-order walk with a stack of (block_id, key_index) tuples - the stack holds IDs, not node objects, so memory stays bounded.

**Reflection:**
Good planning session. The math checks out and the algorithm is clear in my head. No code yet, but I know exactly what I'm building. Tomorrow (or next session) I'll start on file I/O and the header.

---

## Session 2 - 2026-05-07 @ 10:33 AM
### File I/O and Header Structure

**Thoughts so far:**
The design from last session is solid. Now it's time to actually write code. I want to get the low-level I/O right before anything else, because if the byte layout is wrong, nothing will work and it'll be hard to debug. The big-endian constraint is Python-friendly - `int.to_bytes(8, 'big')` and `int.from_bytes(b, 'big')` handle it cleanly.

**Plan for this session:**
- Implement int/bytes conversion helpers
- Implement header read/write
- Implement the `create` command
- Write node serialization/deserialization stubs

**Work log:**

Implemented the core I/O layer. The header is 3 fields at fixed offsets, padded to 512 bytes. After create, the header has root_id=0 (empty tree) and next_block_id=1 (block 0 is reserved for the header, so the first node goes at block 1).

Node offsets:
- 0: block_id
- 8: parent_id
- 16: num_keys
- 24: keys[0..18] (19 * 8 = 152 bytes, ends at 176)
- 176: values[0..18] (19 * 8 = 152 bytes, ends at 328)
- 328: children[0..19] (20 * 8 = 160 bytes, ends at 488)
- 488-511: unused

Also implemented `open_and_validate` which checks the magic number. Any command that opens an existing file goes through this.

**Reflection:**
Clean session. The I/O layer is the foundation and it's simple. The magic number check gives a good guard against accidentally running commands on wrong files.

---

## Session 3 - 2026-05-07 @ 12:01 PM
### B-Tree Node Structure and Create Command

**Thoughts so far:**
I/O layer is done. Now I need the node data structure and the create command fully working. I also need to make sure the node representation in memory is clean - I'm using plain dicts with fixed-size lists for keys, values, and children. This makes serialization straightforward.

**Plan for this session:**
- Finalize node dict structure
- Implement load_node and write_node
- Implement new_node helper
- Complete the create command
- Make sure is_leaf detection works

**Work log:**

Nodes are represented as dicts:
```
{
  'block_id': int,
  'parent_id': int,
  'num_keys': int,
  'keys': [int] * 19,     # full-size, only [:num_keys] are valid
  'values': [int] * 19,
  'children': [int] * 20  # 0 means no child (leaf indicator)
}
```

A node is a leaf when children[0] == 0. Since we never mix leaf and internal node roles in a standard B-Tree, checking the first child pointer is sufficient.

The create command validates the file doesn't exist yet, then writes the initial header block. That's it - no nodes written until the first insert.

**Reflection:**
Satisfying to see the node layout come together. The fixed-size lists make serialization O(1) with no special cases. The is_leaf check is simple but I should double-check it on edge cases - a newly created internal node after a split will have children[0] set, which is correct.

---

## Session 4 - 2026-05-07 @ 1:38 PM
### Insert and Split Logic

**Thoughts so far:**
This is the hardest part. The split logic has to be exactly right, and the 3-node memory constraint adds pressure. I've planned the top-down approach and now I need to execute it carefully. One thing I keep thinking about: when we split a node that has children, those children's parent_id fields need to be updated. Each such update requires loading a child node. I'll do those updates after writing the three split nodes to disk, one grandchild at a time. That keeps memory at parent + grandchild = 2 nodes during the parent pointer fixups.

**Plan for this session:**
- Implement split_child(f, parent, child_idx, next_block_id)
- Implement btree_insert(f, root_id, next_block_id, key, value)
- Implement the insert command (argument parsing, file validation, header sync)
- Handle duplicate keys (update value)

**Work log:**

The split_child function:
1. Load child (2 nodes: parent + child)
2. Create sibling (3 nodes: parent + child + sibling)
3. Move the right half of child's keys/values/children to sibling
4. Push the median key up into parent
5. Write child and sibling to disk
6. Update sibling's children's parent pointers one at a time (2 nodes at a time: parent still needed? No - parent is the caller's concern. Just sibling_block_id + grandchild = 2 nodes)

After split, btree_insert walks down the tree. The root split case is handled first (creates a new root, splits old root as its child). Then the descent loop: at each internal node, load the child we'd descend into; if it's full, split it proactively before descending. This keeps the invariant that we always insert into a non-full node.

Duplicate keys update the existing value rather than inserting a second entry.

**Reflection:**
This session took the longest. Lots of index arithmetic and off-by-one potential in the split. The key insight that made it clean: split_child takes the parent in memory (so the caller manages parent lifetime) and loads the child itself. The parent is written by the caller after split_child returns. This keeps responsibilities clear.

---

## Session 5 - 2026-05-07 @ 3:02 PM
### Search and Load Commands

**Thoughts so far:**
Insert is done. Search is much simpler - just walk down the tree, loading one node at a time, following child pointers. The load command is basically repeated inserts from a CSV file.

**Plan for this session:**
- Implement btree_search
- Implement search command
- Implement load command (parse CSV, call insert for each row)
- Handle file not found and format errors

**Work log:**

Search is a clean iterative descent: at each node, binary search the keys; if found, return the pair; if leaf, return not found; otherwise follow the appropriate child pointer. At most 1 node in memory at a time.

Load reads each CSV line, splits on comma, validates both fields as integers, and calls the same insert logic. Handles empty lines and lines with wrong number of fields gracefully.

The open_and_validate helper does double duty here - it's called by both search and load to check the magic number before doing anything.

**Reflection:**
Short session, cleanly done. The modular design from earlier sessions paid off here - search and load were nearly mechanical to implement once the underlying btree functions were solid.

---

## Session 6 - 2026-05-07 @ 4:41 PM
### Print and Extract Commands

**Thoughts so far:**
Print and extract need an in-order traversal of the B-Tree. With the 3-node constraint, I can't hold the whole path in memory. My plan from Session 1: a stack of (block_id, key_index) tuples, loading one node at a time. The stack holds integer pairs, not node dicts.

**Plan for this session:**
- Implement btree_inorder generator (iterative in-order traversal)
- Implement print command
- Implement extract command
- Verify the traversal never holds more than 1 node object in memory

**Work log:**

The iterative in-order traversal uses a stack of (block_id, key_index) tuples. The algorithm:
1. Follow left child pointers to the leftmost leaf, pushing (block_id, 0) for each node visited (loading and immediately discarding each node after reading children[0])
2. Pop (block_id, key_idx) from stack
3. If key_idx < num_keys: yield keys[key_idx], values[key_idx]; push (block_id, key_idx+1); descend into children[key_idx+1]
4. If key_idx >= num_keys: pop (already done)

At every point, at most one node dict exists in Python scope (the one just loaded for the current operation). The stack is just tuples of integers.

Extract is identical but writes `key,value\n` to a file instead of printing. The output file must not exist yet (same constraint as create).

**Reflection:**
The generator pattern worked nicely here - btree_inorder is a generator that yields (key, value) pairs, and both print and extract consume it. Clean separation. Verified the memory constraint holds by tracing through the code: del node is called before any recursive descent, so the count stays at 1.

---

## Session 7 - 2026-05-07 @ 6:15 PM
### Testing and Final Review

**Thoughts so far:**
All commands are implemented. Now I need to manually trace through the logic for correctness and make sure error handling is thorough. I'll also clean up the README.

**Plan for this session:**
- Trace through insert/split with small examples
- Check all error conditions are handled
- Verify the 3-node constraint isn't violated anywhere
- Write the final README
- Clean up any rough edges

**Work log:**

Traced through a sequence of inserts (1 through 25) mentally:
- Inserts 1-19: fill the root leaf
- Insert 20: root is full (19 keys), triggers root split. New root created, old root split into two leaves (9 keys each), key 10 pushed into new root. Then 20 inserted into right leaf.
- Confirmed the median index: mid = T - 1 = 9. Keys 0..8 stay in left child (9 keys), key 9 becomes median in parent, keys 10..18 go to right child (9 keys). That's 9 + 1 + 9 = 19. Correct.

Checked all error conditions:
- create: file exists -> error, no modification
- insert/search/load/print/extract: file not found -> error; bad magic -> error
- load: CSV file not found -> error
- extract: output file exists -> error, no modification
- Invalid number of arguments for each command

Reviewed 3-node constraint one more time:
- split_child: parent + child + sibling = 3 (then drops to parent + grandchild = 2 during parent pointer fixups)
- btree_insert descent: node + child_to_check = 2 (split_child called with node, which adds child + sibling = total 3)
- search: 1 node at a time
- inorder traversal: 1 node at a time

All good.

**Reflection:**
Solid project. The 3-node constraint was the most interesting challenge - it forced a clean, disciplined approach to every operation. The top-down split strategy was the right call; it made insert naturally fit the constraint without backtracking. If I had time, I'd add a small test harness, but the logic traces correctly.
