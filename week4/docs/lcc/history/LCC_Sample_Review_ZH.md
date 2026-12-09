# LCC-Python 验证集抽样 —— 自动预检表（标注前快照）

> 最终 30 条人工核验见 [`LCC_Sample_Verification_ZH.csv`](../../../annotations/lcc/LCC_Sample_Verification_ZH.csv)、[`LCC_Verification_Audit_ZH.md`](../LCC_Verification_Audit_ZH.md)。

数据集：`microsoft/LCC_python`，split `validation`（共 10000 条），固定 seed `20261207`，抽取 30 条。

完整 context 在本地 `results/lcc_sample_30/sample.jsonl`（未提交）；indices 与哈希在 [`manifests/lcc/LCC_Sample_Manifest.json`](../../../manifests/lcc/LCC_Sample_Manifest.json)；由 `lcc_sample.py` 生成。

> **说明**：这是标注前快照，保留脚本自动检查和摘录；最终 30 条人工结论以
> [`LCC_Sample_Verification_ZH.csv`](../../../annotations/lcc/LCC_Sample_Verification_ZH.csv)
> 和 [`LCC_Verification_Audit_ZH.md`](../LCC_Verification_Audit_ZH.md) 为准。
> 快照当时 3/30“可复制”；自动预检标了 2/30“docstring 续行”（3713、5088），
> 人工核验确认 9707 也是 IOStream 类 docstring 内的 testcode 示例，最终 3 条 docstring。

**人工核验请先看可读版**：运行 `python lcc_export_readable.py`，打开 `results/lcc_readable/README.md`（每条一个文件夹，含 `context.py`、带行号的 `context_numbered.txt`、`target.txt`、`review.md`）。不要直接读 `sample.jsonl`。

**人工核验结果请填在** [LCC_Sample_Verification_ZH.csv](../../../annotations/lcc/LCC_Sample_Verification_ZH.csv)，
列说明见 [LCC_Sample_Verification_README_ZH.md](../LCC_Sample_Verification_README_ZH.md)。

## 自动预检结论（历史快照）

结构检查（30/30 抓取成功）：

- 0 条空 target、0 条多行 target、0 条 context 缺末尾换行；
- 3/30 的 target 整行（去首尾空白）在 context 中出现过（indices 2340、3277、5224），可被“复制”；变量名或子串出现不算；
- 最后 5 行内没有 target，因此不存在尾行直接复制；
- 自动预检标 2/30 的 target 是 docstring/说明文字续行（indices 3713、5088）；人工核验确认
  9707 也是 IOStream 类 docstring 内 testcode 示例，最终 3 条 docstring（3713、5088、9707）；
- context 长度 201–1,223 行。

Analyzer 适用性（第 2 周 `analyze()`）：0/30 可解析。

- 0/30 能完成 Week-2 analyzer 分析；17/30 Python 解析失败（9 个 SyntaxError、8 个 IndentationError；context 常在代码块中间截断）；
- 13/30 Python 能解析，但超出受限子集（8 个 import、5 个 expression/assignment 形式），且没有一个以 `result` 为目标赋值；
- 因此 analyzer_union 不能直接套到 LCC，LCC 也没有“正确证据”标注。

## 汇总

| 检查项 | 数量 |
|---|---:|
| 空白 target | 0/30 |
| 可从 context 复制 | 3/30 |
| 可从最后 5 行复制 | 0/30 |
| 缺末尾换行 | 0/30 |
| 多行 target | 0/30 |
| analyzer 可解析 | 0/30 |
| analyzer 失败 | 30/30 |

## 逐项表

| # | index | target（截断） | context 行数 | 标记 | analyzer |
|---:|---:|---|---:|---|---|
| 1 | 186 | `		self.old_path = os.environ['PATH']` | 219 | analyzer 失败 | SyntaxError: invalid syntax (<unknown>, line 122) |
| 2 | 407 | `        return self._sess.run(self.predict_op, feed_dict=feed_dict)` | 216 | analyzer 失败 | ValueError: Unsupported top-level statement: ImportFrom |
| 3 | 1332 | `        for par in ['(', '[', '|', '\\{', '\\langle', '.']:` | 496 | analyzer 失败 | IndentationError: expected an indented block after 'eli |
| 4 | 1373 | `  key = response.getQuery()['key']` | 218 | analyzer 失败 | ValueError: Unsupported top-level statement: Import |
| 5 | 1672 | `                bitbake(' %s %s -c cleanall' % (rootfs_pkg, boot_pkg))` | 216 | analyzer 失败 | ValueError: Unsupported top-level statement: ImportFrom |
| 6 | 2066 | `        if not int(self._instrument.query("INIT:CONT?")) == 0:` | 482 | analyzer 失败 | IndentationError: expected an indented block after func |
| 7 | 2340 | `    qsar = QSAR(atoms)` | 526 | 可复制、analyzer 失败 | ValueError: Unsupported top-level statement: Expr |
| 8 | 2368 | `        vline_names = self._context.subplots[subplotName].vlines` | 201 | analyzer 失败 | ValueError: Unsupported top-level statement: ImportFrom |
| 9 | 2417 | `            if selversion >= OLPROTO_VER_NINETH:` | 379 | analyzer 失败 | SyntaxError: invalid syntax (<unknown>, line 57) |
| 10 | 2539 | `	zern_basismat = zern_data['modesmat'][:nmodes]` | 283 | analyzer 失败 | ValueError: Unsupported top-level statement: Expr |
| 11 | 3277 | `        output = install(fail_on_error=False)` | 805 | 可复制、analyzer 失败 | IndentationError: expected an indented block after 'wit |
| 12 | 3343 | `                oldstream = self.sid2streaminfo[self.oldsid]['stream']` | 539 | analyzer 失败 | SyntaxError: invalid syntax (<unknown>, line 66) |
| 13 | 3444 | `                value = float(quota['value']) / (1024 * 1024 * 1024)` | 477 | analyzer 失败 | IndentationError: expected an indented block after 'if' |
| 14 | 3713 | `                full_list (list): list of symbol` | 318 | analyzer 失败 | SyntaxError: unterminated triple-quoted string literal  |
| 15 | 3908 | `            for ctr, pnts in zip(centers, [[0,1],[2],[3,4]]):` | 257 | analyzer 失败 | ValueError: Unsupported top-level statement: Expr |
| 16 | 4349 | `                        values = tuple(info['options'][v.strip()]` | 288 | analyzer 失败 | IndentationError: expected an indented block after 'try |
| 17 | 4905 | `        (tvdb_id, season, episodes) = self._find_info()` | 814 | analyzer 失败 | ValueError: Unsupported top-level statement: ImportFrom |
| 18 | 5088 | `        xblock (XBlock): The component being edited.` | 445 | analyzer 失败 | SyntaxError: unterminated triple-quoted string literal  |
| 19 | 5224 | `        layers = dataobjects.getAllLayers()` | 392 | 可复制、analyzer 失败 | IndentationError: expected an indented block after func |
| 20 | 5386 | `            elif name == 'text':` | 305 | analyzer 失败 | ValueError: Unsupported top-level statement: ImportFrom |
| 21 | 6178 | `                        pp = np.array(self.calib_points[-1])` | 213 | analyzer 失败 | SyntaxError: Missing parentheses in call to 'print'. Di |
| 22 | 6632 | `                    elif self._resolve_strategies[container_type] is None:` | 549 | analyzer 失败 | ValueError: Unsupported top-level statement: ImportFrom |
| 23 | 7144 | `        'func' :  CXRefRole(fix_parens=True),` | 217 | analyzer 失败 | SyntaxError: '{' was never closed (<unknown>, line 217) |
| 24 | 7780 | `	elif(split[0] == 'views'):` | 215 | analyzer 失败 | ValueError: Unsupported top-level statement: Import |
| 25 | 7988 | `        out,err = p.communicate()` | 392 | analyzer 失败 | SyntaxError: invalid decimal literal (<unknown>, line 2 |
| 26 | 8794 | `            if isinstance(student_float, complex):` | 1223 | analyzer 失败 | IndentationError: expected an indented block after 'if' |
| 27 | 8798 | `                        estimation = change['original_values']['estimate']` | 618 | analyzer 失败 | IndentationError: expected an indented block after 'if' |
| 28 | 9707 | `            await stream.connect(("friendfeed.com", 80))` | 1196 | analyzer 失败 | SyntaxError: unterminated triple-quoted string literal  |
| 29 | 9733 | `            offset = self.temp_profile.tagDESKTOP(offset).rpdeskNext` | 230 | analyzer 失败 | ValueError: Unsupported top-level statement: Expr |
| 30 | 9948 | `        if env_c != _concat and callable(env_c):` | 329 | analyzer 失败 | ValueError: Unsupported top-level statement: Expr |

## 摘录（context 最后 4 行，然后 target）

### 1. index 186
```python

		logging.getLogger().setLevel(logging.WARN)

		download._downloads = {}
>>> 		self.old_path = os.environ['PATH']
```

### 2. index 407
```python
        Returns:
            answers: Tensor (None, vocab_size)
        """
        feed_dict = {self._stories: stories, self._queries: queries}
>>>         return self._sess.run(self.predict_op, feed_dict=feed_dict)
```

### 3. index 1332
```python
        frac = mfrac()
        node.append(frac)
        node = frac
    elif name == 'left':
>>>         for par in ['(', '[', '|', '\\{', '\\langle', '.']:
```

### 4. index 1373
```python

  if 'key' not in response.getQuery():
    response.make418()
    return
>>>   key = response.getQuery()['key']
```

### 5. index 1672
```python
                    result = runCmd('ssh %s root@%s %s' % (sshargs, qemu.ip, testcommand))
                    self.assertEqual(result.status, 0, 'File %s was not created at firts boot'% fileboot_name)

                #Step 5
>>>                 bitbake(' %s %s -c cleanall' % (rootfs_pkg, boot_pkg))
```

### 6. index 2066
```python
        return int(self._instrument.query("SAMP:COUN?"))

    @samples.setter
    def samples(self, points):
>>>         if not int(self._instrument.query("INIT:CONT?")) == 0:
```

### 7. index 2340
```python
        plt.show()

    from ase.visualize import view
    view(atoms)
>>>     qsar = QSAR(atoms)
```

### 8. index 2368
```python
            self._selector_window = None

    def _create_rm_window(self, subplotName):
        line_names = list(self._context.subplots[subplotName].lines.keys())
>>>         vline_names = self._context.subplots[subplotName].vlines
```

### 9. index 2417
```python
            r['seeder'] = torrent['num_seeders']
            # Arno: TODO: sending category doesn't make sense as that's user-defined
            # leaving it now because of time constraints
            r['category'] = torrent['category']
>>>             if selversion >= OLPROTO_VER_NINETH:
```

### 10. index 2539
```python
		zern_data['covmat_in'] = tmp_zern['covmat_in']
		zern_data['mask'] = tmp_zern['mask']

	zern_basis = zern_data['modes'][:nmodes]
>>> 	zern_basismat = zern_data['modesmat'][:nmodes]
```

### 11. index 3277
```python
    # ensure spack.yaml in directory
    tmpdir.ensure('spack.yaml')

    with tmpdir.as_cwd():
>>>         output = install(fail_on_error=False)
```

### 12. index 3343
```python
            #print >>sys.stderr,"VideoRawVLCServer:ReadDataCallback: stream override sid",sid
            
            if self.oldsid is not None and self.oldsid != sid:
                # Switched streams, garbage collect old
>>>                 oldstream = self.sid2streaminfo[self.oldsid]['stream']
```

### 13. index 3444
```python

        result = {}
        for quota in tenant_quotas:
            if quota['unit'] == 'bytes':
>>>                 value = float(quota['value']) / (1024 * 1024 * 1024)
```

### 14. index 3713
```python
            At present only replace the ":".
            See the following website for all the special characters
            http://www.blooberry.com/indexdot/html/topics/urlencoding.htm
            Args:
>>>                 full_list (list): list of symbol
```

### 15. index 3908
```python
            if i == self.inter_crv:
                centers = self.off
            else:
                centers = [ctr[i] for ctr in self.ctr]
>>>             for ctr, pnts in zip(centers, [[0,1],[2],[3,4]]):
```

### 16. index 4349
```python
            # Add default values
            if info['defaultvalue'] is not None:
                if info['type'] == 'enum':
                    try:
>>>                         values = tuple(info['options'][v.strip()]
```

### 17. index 4905
```python
        # reset per-file stuff
        self.in_history = False

        # try to find the file info
>>>         (tvdb_id, season, episodes) = self._find_info()
```

### 18. index 5088
```python

    This pre-processes partition information to simplify the template.

    Arguments:
>>>         xblock (XBlock): The component being edited.
```

### 19. index 5224
```python
        except:
            pass

    def resolveDataObjects(self):
>>>         layers = dataobjects.getAllLayers()
```

### 20. index 5386
```python
            if name == 'oned':
                self.updateOptionsOneD(node)
            elif name == 'twod':
                self.updateOptionsTwoD(node)
>>>             elif name == 'text':
```

### 21. index 6178
```python

                    dist = None

                    if len(self.calib_points) > 0:
>>>                         pp = np.array(self.calib_points[-1])
```

### 22. index 6632
```python
                                new_machine_id = self.getNewId(machine_id)
                                instance_container.setMetaDataEntry("machine", new_machine_id)

                        containers_to_add.append(instance_container)
>>>                     elif self._resolve_strategies[container_type] is None:
```

### 23. index 7144
```python
        'type':     CObject,
        'var':      CObject,
    }
    roles = {
>>>         'func' :  CXRefRole(fix_parens=True),
```

### 24. index 7780
```python
	elif(split[0] == 'random'):
		populateImages(serverRequest('pwg.categories.getImages', {'order':'random', 'per_page':plugin.getSetting('limit')}))
	elif(split[0] == 'sync'):
		syncServer()
>>> 	elif(split[0] == 'views'):
```

### 25. index 7988
```python
    Executes a commmand and returns the result, or None on error
    """
    try:
        p = subprocess.Popen([cmd, arg], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
>>>         out,err = p.communicate()
```

### 26. index 8794
```python
        except Exception:
            raise general_exception
        # End `evaluator` block -- we figured out the student's answer!
        if self.range_tolerance:
>>>             if isinstance(student_float, complex):
```

### 27. index 8798
```python

                if 'estimate' in change['new_values']:
                    old_points = None
                    if change['original_values']['estimate']:
>>>                         estimation = change['original_values']['estimate']
```

### 28. index 9707
```python

        async def main():
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, 0)
            stream = tornado.iostream.IOStream(s)
>>>             await stream.connect(("friendfeed.com", 80))
```

### 29. index 9733
```python

            # Add the derived overlay to the profile so we can walk the list
            # of window stations.
            self.temp_profile.add_overlay(overlay)
>>>             offset = self.temp_profile.tagDESKTOP(offset).rpdeskNext
```

### 30. index 9948
```python
        return itms

    if not callable(c):
        env_c = env['_concat']
>>>         if env_c != _concat and callable(env_c):
```

