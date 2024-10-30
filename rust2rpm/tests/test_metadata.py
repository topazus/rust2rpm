import pytest
from cargo2rpm.semver import Comparator
from cargo2rpm.semver import Op as Operator

from rust2rpm.metadata import _is_strict_dep, package_uses_rust_1_60_feature_syntax


# test input derived from test fixtures in cargo2rpm
@pytest.mark.parametrize(
    ("features", "expected"),
    [
        # ahash-0.8.3
        (
            {
                "atomic-polyfill": ["dep:atomic-polyfill", "once_cell/atomic-polyfill"],
                "compile-time-rng": ["const-random"],
                "const-random": ["dep:const-random"],
                "default": ["std", "runtime-rng"],
                "getrandom": ["dep:getrandom"],
                "no-rng": [],
                "runtime-rng": ["getrandom"],
                "serde": ["dep:serde"],
                "std": [],
            },
            True,
        ),
        # assert_cmd-2.0.8
        (
            {
                "color": ["dep:yansi", "dep:concolor", "concolor?/std", "predicates/color"],
                "color-auto": ["color", "concolor?/auto"],
            },
            True,
        ),
        # assert_fs-1.0.10
        (
            {
                "color": ["dep:yansi", "dep:concolor", "predicates/color"],
                "color-auto": ["color", "concolor?/auto"],
            },
            True,
        ),
        # autocfg-1.1.0
        (
            {},
            False,
        ),
        # bstr-1.2.0
        (
            {
                "alloc": ["serde?/alloc"],
                "default": ["std", "unicode"],
                "serde": ["dep:serde"],
                "std": ["alloc", "memchr/std", "serde?/std"],
                "unicode": ["dep:once_cell", "dep:regex-automata"],
            },
            True,
        ),
        # cfg-if-1.0.0
        (
            {
                "compiler_builtins": ["dep:compiler_builtins"],
                "core": ["dep:core"],
                "rustc-dep-of-std": ["core", "compiler_builtins"],
            },
            False,
        ),
        # clap-4.1.4
        (
            {
                "cargo": ["dep:once_cell"],
                "color": ["dep:is-terminal", "dep:termcolor"],
                "debug": ["clap_derive?/debug", "dep:backtrace"],
                "default": ["std", "color", "help", "usage", "error-context", "suggestions"],
                "deprecated": ["clap_derive?/deprecated"],
                "derive": ["dep:clap_derive", "dep:once_cell"],
                "env": [],
                "error-context": [],
                "help": [],
                "std": [],
                "string": [],
                "suggestions": ["dep:strsim", "error-context"],
                "unicode": ["dep:unicode-width", "dep:unicase"],
                "unstable-doc": ["derive", "cargo", "wrap_help", "env", "unicode", "string", "unstable-replace"],
                "unstable-grouped": [],
                "unstable-replace": [],
                "unstable-v5": ["clap_derive?/unstable-v5", "deprecated"],
                "usage": [],
                "wrap_help": ["help", "dep:terminal_size"],
            },
            True,
        ),
        # gstreamer-0.19.7
        (
            {
                "default": [],
                "dox": ["ffi/dox", "glib/dox", "serde"],
                "serde": ["num-rational/serde", "dep:serde", "serde_bytes"],
                "serde_bytes": ["dep:serde_bytes"],
                "v1_16": ["ffi/v1_16"],
                "v1_18": ["ffi/v1_18", "v1_16"],
                "v1_20": ["ffi/v1_20", "v1_18"],
                "v1_22": ["ffi/v1_22", "v1_20"],
            },
            True,
        ),
        # human-panic-1.1.0
        (
            {"color": ["dep:termcolor", "dep:concolor"], "default": ["color"], "nightly": []},
            True,
        ),
        # hyperfine-1.15.0
        (
            {"windows_process_extensions_main_thread_handle": []},
            False,
        ),
        # libc-0.2.139
        (
            {
                "align": [],
                "const-extern-fn": [],
                "default": ["std"],
                "extra_traits": [],
                "rustc-dep-of-std": ["align", "rustc-std-workspace-core"],
                "rustc-std-workspace-core": ["dep:rustc-std-workspace-core"],
                "std": [],
                "use_std": ["std"],
            },
            False,
        ),
        # predicates-2.1.5
        (
            {
                "color": ["dep:yansi", "dep:concolor", "concolor?/std"],
                "color-auto": ["color", "concolor?/auto"],
                "default": ["diff", "regex", "float-cmp", "normalize-line-endings"],
                "diff": ["dep:difflib"],
                "float-cmp": ["dep:float-cmp"],
                "normalize-line-endings": ["dep:normalize-line-endings"],
                "regex": ["dep:regex"],
                "unstable": [],
            },
            True,
        ),
        # proc-macro2-1.0.50
        (
            {"default": ["proc-macro"], "nightly": [], "proc-macro": [], "span-locations": []},
            False,
        ),
        # quote-1.0.23
        (
            {"default": ["proc-macro"], "proc-macro": ["proc-macro2/proc-macro"]},
            False,
        ),
        # rand-0.8.5
        (
            {
                "alloc": ["rand_core/alloc"],
                "default": ["std", "std_rng"],
                "getrandom": ["rand_core/getrandom"],
                "libc": ["dep:libc"],
                "log": ["dep:log"],
                "min_const_gen": [],
                "nightly": [],
                "packed_simd": ["dep:packed_simd"],
                "rand_chacha": ["dep:rand_chacha"],
                "serde": ["dep:serde"],
                "serde1": ["serde", "rand_core/serde1"],
                "simd_support": ["packed_simd"],
                "small_rng": [],
                "std": ["rand_core/std", "rand_chacha/std", "alloc", "getrandom", "libc"],
                "std_rng": ["rand_chacha"],
            },
            False,
        ),
        # rand_core-0.6.4
        (
            {
                "alloc": [],
                "getrandom": ["dep:getrandom"],
                "serde": ["dep:serde"],
                "serde1": ["serde"],
                "std": ["alloc", "getrandom", "getrandom/std"],
            },
            False,
        ),
        # rpm-sequoia-1.2.0
        (
            {"default": ["sequoia-openpgp/crypto-nettle"]},
            False,
        ),
        # rust_decimal-1.28.0
        (
            {
                "arbitrary": ["dep:arbitrary"],
                "borsh": ["dep:borsh"],
                "bytecheck": ["dep:bytecheck"],
                "byteorder": ["dep:byteorder"],
                "bytes": ["dep:bytes"],
                "c-repr": [],
                "db-diesel-mysql": ["db-diesel1-mysql"],
                "db-diesel-postgres": ["db-diesel1-postgres"],
                "db-diesel1-mysql": ["diesel1/mysql", "std"],
                "db-diesel1-postgres": ["diesel1/postgres", "std"],
                "db-diesel2-mysql": ["diesel2/mysql", "std"],
                "db-diesel2-postgres": ["diesel2/postgres", "std"],
                "db-postgres": ["byteorder", "bytes", "postgres", "std"],
                "db-tokio-postgres": ["byteorder", "bytes", "postgres", "std", "tokio-postgres"],
                "default": ["serde", "std"],
                "diesel1": ["dep:diesel1"],
                "diesel2": ["dep:diesel2"],
                "legacy-ops": [],
                "maths": [],
                "maths-nopanic": ["maths"],
                "postgres": ["dep:postgres"],
                "rand": ["dep:rand"],
                "rkyv": ["dep:rkyv"],
                "rkyv-safe": ["bytecheck", "rkyv/validation"],
                "rocket": ["dep:rocket"],
                "rocket-traits": ["rocket"],
                "rust-fuzz": ["arbitrary"],
                "serde": ["dep:serde"],
                "serde-arbitrary-precision": ["serde-with-arbitrary-precision"],
                "serde-bincode": ["serde-str"],
                "serde-float": ["serde-with-float"],
                "serde-str": ["serde-with-str"],
                "serde-with-arbitrary-precision": ["serde", "serde_json/arbitrary_precision", "serde_json/std"],
                "serde-with-float": ["serde"],
                "serde-with-str": ["serde"],
                "serde_json": ["dep:serde_json"],
                "std": [
                    "arrayvec/std",
                    "borsh?/std",
                    "bytecheck?/std",
                    "byteorder?/std",
                    "bytes?/std",
                    "rand?/std",
                    "rkyv?/std",
                    "serde?/std",
                    "serde_json?/std",
                ],
                "tokio-pg": ["db-tokio-postgres"],
                "tokio-postgres": ["dep:tokio-postgres"],
            },
            True,
        ),
        # rustix-0.36.8
        (
            {
                "all-apis": [
                    "fs",
                    "io_uring",
                    "mm",
                    "net",
                    "param",
                    "process",
                    "procfs",
                    "rand",
                    "runtime",
                    "termios",
                    "thread",
                    "time",
                ],
                "all-impls": ["os_pipe", "fs-err"],
                "alloc": ["dep:alloc"],
                "cc": ["dep:cc"],
                "compiler_builtins": ["dep:compiler_builtins"],
                "core": ["dep:core"],
                "default": ["std", "use-libc-auxv"],
                "fs": [],
                "fs-err": ["io-lifetimes/fs-err"],
                "io-lifetimes": ["dep:io-lifetimes"],
                "io_uring": ["fs", "net"],
                "itoa": ["dep:itoa"],
                "libc": ["dep:libc"],
                "libc_errno": ["dep:libc_errno"],
                "mm": [],
                "net": [],
                "once_cell": ["dep:once_cell"],
                "os_pipe": ["io-lifetimes/os_pipe"],
                "param": ["fs"],
                "process": [],
                "procfs": ["once_cell", "itoa", "fs"],
                "rand": [],
                "runtime": [],
                "rustc-dep-of-std": [
                    "core",
                    "alloc",
                    "compiler_builtins",
                    "linux-raw-sys/rustc-dep-of-std",
                    "bitflags/rustc-dep-of-std",
                ],
                "std": ["io-lifetimes"],
                "termios": [],
                "thread": [],
                "time": [],
                "use-libc": ["libc_errno", "libc"],
                "use-libc-auxv": ["libc"],
            },
            False,
        ),
        # serde-1.0.152
        (
            {
                "alloc": [],
                "default": ["std"],
                "derive": ["serde_derive"],
                "rc": [],
                "serde_derive": ["dep:serde_derive"],
                "std": [],
                "unstable": [],
            },
            False,
        ),
        # serde_derive-1.0.152
        (
            {"default": [], "deserialize_in_place": []},
            False,
        ),
        # syn-1.0.107
        (
            {
                "clone-impls": [],
                "default": ["derive", "parsing", "printing", "clone-impls", "proc-macro"],
                "derive": [],
                "extra-traits": [],
                "fold": [],
                "full": [],
                "parsing": [],
                "printing": ["quote"],
                "proc-macro": ["proc-macro2/proc-macro", "quote/proc-macro"],
                "quote": ["dep:quote"],
                "test": ["syn-test-suite/all-features"],
                "visit": [],
                "visit-mut": [],
            },
            False,
        ),
        # time-0.3.17
        (
            {
                "alloc": ["serde?/alloc"],
                "default": ["std"],
                "formatting": ["dep:itoa", "std", "time-macros?/formatting"],
                "large-dates": ["time-macros?/large-dates"],
                "local-offset": ["std", "dep:libc", "dep:num_threads"],
                "macros": ["dep:time-macros"],
                "parsing": ["time-macros?/parsing"],
                "quickcheck": ["dep:quickcheck", "alloc"],
                "rand": ["dep:rand"],
                "serde": ["dep:serde", "time-macros?/serde"],
                "serde-human-readable": ["serde", "formatting", "parsing"],
                "serde-well-known": ["serde", "formatting", "parsing"],
                "std": ["alloc"],
                "wasm-bindgen": ["dep:js-sys"],
            },
            True,
        ),
        # tokio-1.25.0
        (
            {
                "bytes": ["dep:bytes"],
                "default": [],
                "fs": [],
                "full": [
                    "fs",
                    "io-util",
                    "io-std",
                    "macros",
                    "net",
                    "parking_lot",
                    "process",
                    "rt",
                    "rt-multi-thread",
                    "signal",
                    "sync",
                    "time",
                ],
                "io-std": [],
                "io-util": ["memchr", "bytes"],
                "libc": ["dep:libc"],
                "macros": ["tokio-macros"],
                "memchr": ["dep:memchr"],
                "mio": ["dep:mio"],
                "net": [
                    "libc",
                    "mio/os-poll",
                    "mio/os-ext",
                    "mio/net",
                    "socket2",
                    "windows-sys/Win32_Foundation",
                    "windows-sys/Win32_Security",
                    "windows-sys/Win32_Storage_FileSystem",
                    "windows-sys/Win32_System_Pipes",
                    "windows-sys/Win32_System_SystemServices",
                ],
                "num_cpus": ["dep:num_cpus"],
                "parking_lot": ["dep:parking_lot"],
                "process": [
                    "bytes",
                    "libc",
                    "mio/os-poll",
                    "mio/os-ext",
                    "mio/net",
                    "signal-hook-registry",
                    "windows-sys/Win32_Foundation",
                    "windows-sys/Win32_System_Threading",
                    "windows-sys/Win32_System_WindowsProgramming",
                ],
                "rt": [],
                "rt-multi-thread": ["num_cpus", "rt"],
                "signal": [
                    "libc",
                    "mio/os-poll",
                    "mio/net",
                    "mio/os-ext",
                    "signal-hook-registry",
                    "windows-sys/Win32_Foundation",
                    "windows-sys/Win32_System_Console",
                ],
                "signal-hook-registry": ["dep:signal-hook-registry"],
                "socket2": ["dep:socket2"],
                "stats": [],
                "sync": [],
                "test-util": ["rt", "sync", "time"],
                "time": [],
                "tokio-macros": ["dep:tokio-macros"],
                "tracing": ["dep:tracing"],
                "windows-sys": ["dep:windows-sys"],
            },
            False,
        ),
        # unicode-xid-0.2.4
        (
            {"bench": [], "default": [], "no_std": []},
            False,
        ),
        # zbus-3.8.0
        (
            {
                "async-executor": ["dep:async-executor"],
                "async-io": ["dep:async-io", "async-executor", "async-task", "async-lock"],
                "async-lock": ["dep:async-lock"],
                "async-task": ["dep:async-task"],
                "chrono": ["zvariant/chrono"],
                "default": ["async-io"],
                "gvariant": ["zvariant/gvariant"],
                "lazy_static": ["dep:lazy_static"],
                "quick-xml": ["dep:quick-xml"],
                "serde-xml-rs": ["dep:serde-xml-rs"],
                "time": ["zvariant/time"],
                "tokio": ["dep:tokio", "lazy_static"],
                "tokio-vsock": ["dep:tokio-vsock", "tokio"],
                "url": ["zvariant/url"],
                "uuid": ["zvariant/uuid"],
                "vsock": ["dep:vsock", "dep:async-io"],
                "windows-gdbus": [],
                "xml": ["serde-xml-rs"],
            },
            True,
        ),
        # zoxide-0.9.0
        (
            {"default": [], "nix-dev": []},
            False,
        ),
    ],
)
def test_package_uses_rust_1_60_feature_syntax(features: dict[str, list[str]], *, expected: bool):
    assert package_uses_rust_1_60_feature_syntax(features) == expected


@pytest.mark.parametrize(
    ("comp", "expected"),
    [
        (Comparator(Operator.TILDE, 0, 1, None, None), False),
        (Comparator(Operator.TILDE, 0, None, None, None), False),
        (Comparator(Operator.TILDE, 1, None, None, None), False),
        (Comparator(Operator.TILDE, 1, 0, None, None), True),
        (Comparator(Operator.CARET, 1, 0, None, None), False),
        (Comparator(Operator.WILDCARD, 0, 1, None, None), False),
        (Comparator(Operator.WILDCARD, 1, 0, None, None), True),
        (Comparator(Operator.WILDCARD, 1, None, None, None), False),
        (Comparator(Operator.EXACT, 1, 2, None, None), True),
        (Comparator(Operator.EXACT, 1, 2, 3, None), False),
        (Comparator(Operator.EXACT, 0, 1, None, None), False),
        (Comparator(Operator.EXACT, 0, None, None, None), False),
    ],
    ids=repr,
)
def test_is_strict_dep(comp: Comparator, *, expected: bool):
    assert _is_strict_dep(comp) == expected
