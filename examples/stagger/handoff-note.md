# 工作交接

## 当前目标

```text
Decide whether the numbered output row exists in stagger longest mode, given the shifted column lengths. Rows start at one.
```

## 原始摘录

```text
either the documentation is misleading or the implementation is incorrect
```

## 候选解释

**first_column**

```text
Stop when the first shifted column finishes
(row ≤ first_length)
```

**all_columns**

```text
Keep going until all shifted columns finish
(row ≤ longest_length)
```

## 仍待决定

```text
Should longest mode end with the first shifted column, or wait for all columns?
```

## 草稿采用的假设

```text
first_column
Explore the stopping rule described for the first output column. The issue leaves this choice open.
```

## 能区分候选的输入

```json
{"first_length": 4, "longest_length": 5, "row": 5}
```

原草稿记录的预期结果

```json
{"all_columns": true, "first_column": false}
```

本次已在所给仓库复核这些预期。草稿仍待用户选择。

## 本地补丁

```diff
--- a/more_itertools/more.py
+++ b/more_itertools/more.py
@@ -1910,8 +1910,14 @@
     sequence. Specify *fillvalue* to use some other value.
 
     """
+    if longest and len(offsets):
+        offsets = tuple(offsets)
+        clock, *children = tee(iterable, len(offsets) + 1)
+        first_column = zip_offset(clock, offsets=offsets[:1], fillvalue=fillvalue)
+        rows = zip_offset(*children, offsets=offsets, longest=True, fillvalue=fillvalue)
+        return (row for _, row in zip(first_column, rows))
+
     children = tee(iterable, len(offsets))
-
     return zip_offset(
         *children, offsets=offsets, longest=longest, fillvalue=fillvalue
     )

```

## 仓库证据

导出时，以下文件的内容与记录的 SHA-256 一致。

```text
more_itertools/more.py  1bdc5f323ea18906436a42268b942d5b4d15ac8b3ff17c1211a59fb192fa068e
```
