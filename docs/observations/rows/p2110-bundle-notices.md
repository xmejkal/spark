# P2110: the licenses of the packages inside converter.mjs: rows

Card: [P2110 #2977](https://github.com/xmejkal/spark/issues/2977). A development-time generator, its output and a test. One refuter on Opus. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a bundled package has no notice | PR refuter 1 | rejected | every `// ` mark in the bundle is spark's own source or one of the 9 packages, no mark has a nested `node_modules` path; `@flatten-js/interval-tree` is inside `@flatten-js/core`'s own build, with the same author and MIT text |
| 2 | a notice's text or version is wrong | PR refuter 2 | rejected | each of the 9 blocks equals the installed LICENSE, and each version equals bun.lock |
| 3 | a package also needs a NOTICE file | PR refuter 3 | rejected | no bundled package ships NOTICE, AUTHORS or COPYING; all are MIT or ISC |
| 4 | circuit-json's notice says its text comes with the bundled version, but the LICENSE was added upstream at 0.0.526 | PR refuter 4 | acted | the source line says so, and that 0.0.500 declares ISC in its package.json |
| 5 | the test compares names only, so a wrong version, an empty text or a bun.lock bump with no rebuild passes | PR refuter 5 | acted | the test also checks each heading's version against bun.lock and each block's text; a wrong version, planted by hand, fails it. No mutation row: the generator runs only where node_modules is installed, and the test pins its output |
| 6 | the notices file holds a home path | PR refuter 6 | rejected | no `/Users/` path and no user name |
| 7 | ruff or the architecture rules refuse the new file | PR refuter 7 | rejected | ruff: all checks passed; `tools/measure.py --rules`: no new breach |
