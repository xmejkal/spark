# P1821: the requirements page answers the removal question: rows

Card: [P1821 #2596](https://github.com/xmejkal/spark/issues/2596). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `--reply` on the CLI is a second channel that an agent can fill, with the trust of the replies file | plan risks | raised | [P1789 #2553](https://github.com/xmejkal/spark/issues/2553); stdio and `--http` do not take `reply` until then |
| 2 | a replies file outside the project cannot be a `previewed_inputs` name | build | acted | its bytes go into the fingerprint through the call's values (`WriteRequirements._fingerprint`) |
