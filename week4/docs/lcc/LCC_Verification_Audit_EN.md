# LCC 30-sample verification audit (English)

Chinese version: [LCC_Verification_Audit_ZH.md](LCC_Verification_Audit_ZH.md).

Rows: 30; 27 code / 3 docstring; dates ISO; source: `annotations/lcc/LCC_Sample_Verification_EN.csv`.

## Per-row audit

| index | type | copyable | evidence lines | cited lines | target-name overlap | status |
|---:|---|---|---|---:|---:|---|
| 186 | code | no | 182-183;188-199;218 | 15 | 3 (environ, os, self) | OK |
| 407 | code | no | 132;138-139;202-203;206-216 | 16 | 5 (_sess, feed_dict, predict_op, run, self) | OK |
| 1332 | code | no | 238-240;241-242;389;462-466;496 | 12 | 3 (in, langle, par) | OK |
| 1373 | code | no | 28;105;144;172-180;204-217 | 26 | 3 (getQuery, key, response) | BROAD; NOTE_FIXED |
| 1672 | code | no | 2;160;172-173;181-182;185;200;216 | 9 | 5 (bitbake, boot_pkg, c, rootfs_pkg, s) | OK |
| 2066 | code | no | 354-357;371-373;476-481 | 13 | 6 (CONT, INIT, _instrument, int, query) | OK; NOTE_FIXED |
| 2340 | code | yes | 17-18;391;485-500;508-513;524-525 | 27 | 3 (QSAR, atoms, qsar) | BROAD |
| 2368 | code | no | 9;24;60-64;72-76;200-201 | 14 | 4 (_context, self, subplotName, subplots) | OK |
| 2417 | code | no | 29;178;201;243;362;368-379 | 17 | 3 (OLPROTO_VER_NINETH, if, selversion) | OK; NOTE_FIXED |
| 2539 | code | no | 186;219;221;267-268;277-278;283 | 8 | 3 (modesmat, nmodes, zern_data) | OK |
| 3277 | code | yes | 29;790-794;801-805 | 11 | 4 (False, fail_on_error, install, output) | OK |
| 3343 | code | no | 40;271;493-494;512;524;531;538-539 | 9 | 4 (oldsid, self, sid2streaminfo, stream) | OK |
| 3444 | code | no | 73-74;362-364;393;417;465-477 | 20 | 2 (quota, value) | OK |
| 3713 | docstring | no | - | 0 | 0 () | OK |
| 3908 | code | no | 78;123-128;142-157;229;251-256 | 30 | 5 (centers, ctr, for, in, zip) | BROAD |
| 4349 | code | no | 82;148;222-224;257-268;285-288 | 21 | 6 (info, options, strip, tuple, v) | BROAD |
| 4905 | code | no | 547-553;579;637-641;797;814 | 15 | 5 (_find_info, episodes, season, self, tvdb_id) | OK |
| 5088 | docstring | no | - | 0 | 0 () | OK |
| 5224 | code | yes | 44;200;367-368;392 | 5 | 3 (dataobjects, getAllLayers, layers) | OK |
| 5386 | code | no | 51;230;241;255;285;297-305 | 14 | 3 (elif, name, text) | OK |
| 6178 | code | no | 4;130;203;208-212 | 8 | 4 (array, calib_points, np, self) | OK |
| 6632 | code | no | 55;298-310;489;513;522-527;548 | 23 | 6 (None, _resolve_strategies, container_type, elif, is) | BROAD |
| 7144 | code | no | 18;184;198-217 | 22 | 2 (CXRefRole, func) | BROAD |
| 7780 | code | no | 28-34;39;188-215 | 36 | 3 (elif, split, views) | BROAD |
| 7988 | code | no | 18;326;387-392 | 8 | 3 (err, out, p) | OK |
| 8794 | code | no | 1127;1136-1143;1165-1169;1185;1199;1223 | 17 | 3 (complex, if, student_float) | OK |
| 8798 | code | no | 328;373;606;610-618 | 12 | 3 (change, estimate, original_values) | OK |
| 9707 | docstring | no | - | 0 | 0 () | OK; MANUAL_DOCSTRING |
| 9733 | code | no | 60;64-65;159-161;174-177;184;191-194;229 | 16 | 5 (offset, rpdeskNext, self, tagDESKTOP, temp_profile) | OK |
| 9948 | code | no | 264;317-319;328-329 | 6 | 4 (_concat, callable, env_c, if) | OK |

## Corrections

- 9707: manually verified as a Python example inside the IOStream class docstring (`.. testcode::`); `verdict_target_type=docstring` and `evidence_lines` empty. The automatic pre-check only flagged 3713 and 5088.
- 1373: `verdict_copyable=no`; note updated (semantically identical assignment but extra spaces before =; 215-217 check key).
- 2066: note corrected (357 is `self._instrument = instrument`; 373 is the query).
- 2417: note changed to partial support (comparison pattern derivable; NINETH threshold not uniquely determined).

## Broad evidence ranges (optional tightening, not errors)

1373 (26 lines), 2340 (27 lines), 3908 (30 lines), 4349 (21 lines), 6632 (23 lines), 7144 (22 lines), 7780 (36 lines)

All ranges are within 1..context_lines; no code row lacks evidence; the three full-line copyable rows (2340, 3277, 5224) are marked yes; the three docstring targets (3713, 5088, 9707) have empty evidence as intended.

The evidence lines are the reviewer's selections; the audit checks range validity and that each selection contains target identifiers. It does not prove that the selection is the unique minimal set.
