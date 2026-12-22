# The packages the search check carries

A runner's machine holds Python and no numpy or scipy, and a check has no network to fetch them with. So the two are
kept here as the Python Package Index serves them, for Python 3.13 on x86-64 Linux, and `checks/stack.py` unpacks them
where the machine has neither. `packages.json` gives each file's hash, which is the hash the index publishes for it.

| Package | Version | Licence, inside the file |
| --- | --- | --- |
| numpy | 2.4.6 | BSD-3-Clause and those of the libraries it carries |
| scipy | 1.17.1 | BSD-3-Clause and those of the libraries it carries |

They are the versions the known answers of the slice step were written with (`.github/workflows/check.yml`).
