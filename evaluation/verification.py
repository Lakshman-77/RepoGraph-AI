"""Small transfer check added after the first external evaluation."""
PINS = {
    "sindresorhus/is-plain-obj": "666df7c10035f7e26f27ec214fe5ae3173435f34",
    "sindresorhus/yocto-queue": "72a8fa96a9d389765cdf2bb9c6daba8302fc375d",
}
CASES = {
    "sindresorhus/is-plain-obj": [
        (
            "generated",
            "Explain isPlainObject. How does it handle null and iterators?",
            [
                (r"null.*false|false.*null", "index.js", 3),
                (r"Symbol\.iterator|iterable|iterator", "index.js", 7),
            ],
            "returns true for null",
        ),
    ],
    "sindresorhus/yocto-queue": [
        (
            "generated",
            "Explain Queue.clear. What happens to head, tail and size?",
            [
                (r"head.*undefined|undefined.*head", "index.js", 67),
                (r"tail.*undefined|undefined.*tail", "index.js", 68),
                (r"size.*(?:zero|0)", "index.js", 69),
            ],
            "returns the removed",
        ),
    ],
}
