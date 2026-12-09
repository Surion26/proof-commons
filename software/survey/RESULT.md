# Survey result

Run of 9 December 2026 (workflow "Software survey (experimental)", translator `nightly-2026.12.09-0a8562f`, default settings plus `-filter-trait-methods`,
memory limit 10 GB and time limit 5 minutes per step). Numbers as the run printed them; `result.json` holds the same data.

| Library | Lines of Rust | Functions | Outcome | Functions Lean accepts |
|---|---|---|---|---|
| hashbrown 0.17.2 | 25285 | 607 | translator stopped | 0 |
| syn 3.0.10 | 67023 | 1917 | translator ran out of memory (10 GB) | 0 |
| getrandom 0.4.4 | 2965 | 57 | translator stopped | 0 |
| bitflags 2.13.2 | 6383 | 114 | translator stopped | 0 |
| rand_core 0.10.1 | 1371 | 51 | translated in part | 44 |
| rand 0.10.5 | 10546 | 513 | translator stopped | 0 |
| base64 0.23.1 | 9503 | 202 | translated in part | 175 |
| libc 0.2.191 | 133739 | 6486 | translator stopped | 0 |
| quote 1.0.47 | 3366 | 196 | translator stopped | 0 |
| proc-macro2 1.0.107 | 7706 | 281 | translator stopped | 0 |
| windows-sys 0.101.0 | 343570 | 7 | translated in part | 5 |
| indexmap 2.14.2 | 15647 | 692 | translator stopped | 0 |
| thiserror-impl 2.0.21 | 2468 | - | not readable (procedural macro library) | 0 |
| thiserror 2.0.21 | 2808 | 10 | translated in part | 0 |
| itertools 0.15.0 | 24275 | 1454 | translator ran out of memory (10 GB) | 0 |
| cfg-if 1.0.5 | 234 | 0 | no functions on this platform | 0 |
| memchr 2.8.4 | 15859 | 462 | translator stopped | 0 |
| unicode-ident 1.0.27 | 2147 | 13 | Lean timed out (5 min) | 0 |
| serde 1.0.230 | 17258 | 683 | translated in part | 46 |
| regex-syntax 0.8.12 | 58569 | 1018 | translator stopped | 0 |
| rand_chacha 0.10.0 | 989 | 96 | translated in part | 83 |
| itoa 1.0.19 | 582 | 44 | translated in part | 24 |
| serde_derive 1.0.230 | 8973 | - | not readable (procedural macro library) | 0 |
| serde_json 1.0.157 | 23746 | 1037 | translator stopped | 0 |
| autocfg 1.5.1 | 1364 | 82 | translator stopped | 0 |
| heck 0.5.0 | 864 | 52 | translator stopped | 0 |
| log 0.4.35 | 6341 | 99 | translated in part | 97 |
| once_cell 1.21.4 | 3950 | 90 | translated in part | 83 |
| cc 1.13.0 | 13353 | 617 | translator ran out of memory (10 GB) | 0 |
| regex-automata 0.4.19 | 68673 | 2143 | translator stopped | 0 |
| socket2 0.6.5 | 8270 | 273 | translator timed out (5 min) | 0 |
| smallvec 1.16.6 | 4160 | 168 | translator stopped | 0 |
| digest 0.11.3 | 2984 | 65 | translator stopped | 0 |
| rustix 1.1.6 | 72887 | 482 | translator stopped | 0 |
| block-buffer 0.12.2 | 1193 | 51 | translator stopped | 0 |
| regex 1.13.2 | 12130 | 239 | translated in part | 364 |
| aho-corasick 1.1.5 | 20937 | 787 | translator stopped | 0 |
| cpufeatures 0.3.1 | 656 | 0 | no functions on this platform | 0 |
| linux-raw-sys 0.12.1 | 479901 | 2235 | translated in part | 248 |
| ryu 1.0.23 | 3962 | 66 | translated in part | 33 |
| clap 4.6.10 | 4338 | 0 | no functions on this platform | 0 |
| parking_lot_core 0.10.0 | 3971 | 107 | translated in part | 75 |
| bytes 1.12.2 | 13654 | 672 | translator stopped | 0 |
| windows_x86_64_msvc 0.53.1 | 9 | 0 | no functions on this platform | 0 |
| sha2 0.11.3 | 3419 | 175 | translator stopped | 0 |
| pin-project-lite 0.2.19 | 5920 | 7 | translated in part | 6 |
| parking_lot 0.13.0 | 5369 | 278 | translated in part | 233 |
| mio 1.2.5 | 14047 | 57 | translated in part | 74 |
| http 1.6.0 | 16612 | 933 | translator stopped | 0 |
| strsim 0.11.1 | 1473 | 47 | translated in part | 25 |

Control: `adler2` with its default features: 17 of 17 functions accepted (the first test used it without the `std` feature and had 16).

## Totals

- 50 libraries. 2 could not be read (procedural macro libraries). For 26 the translator stopped without output: a single unsupported item ends the whole library.
- For 22 the translator produced Lean code; 4 of them contain no functions on this platform. No library with functions went through without errors.
- About 25665 functions in the 50 libraries (counted from Charon's output; the count is approximate). Lean accepts the translation of 1615, that is 6 %.
- In the 22 libraries with output alone: 1615 of about 4331 functions, 37 %.
- Of the 1615 accepted functions, 813 are methods of trait implementations (486 of them named `clone`, `fmt`, `eq`, `cmp`, `hash`, `default`, `drop`, `from` and the like, mostly generated code), 219 are closures, 583 are ordinary functions and methods.
- Every accepted function returns a `Result` in the Lean model, so each one gives a "never fails" task: 1615 tasks.

## How to read this

- The 6 % are a lower bound for what the tool can do: the survey translates whole libraries, and one unsupported item stops everything. Translating function by function would save more. The 37 % are an upper hint from the libraries that happened to get through, which are the simpler ones.
- The fixed automatic proof attempt was not run on these tasks. In the first test it settled half of them; generated trait methods are likely to fall to it as well.
- A function that Lean accepts is a task that can be stated. Whether it is worth anything is a separate question.
