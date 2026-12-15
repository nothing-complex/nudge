"""Recognition data for the English Resolve Studio 21.2.1 Linux Color page at 100%.

Each tuple is a search strip inside a control and the SHA-256 prefix of its full
red-channel rectangle. No absolute screen positions. Unknown renderings fail closed.
"""

TILES = {
    "primaries-off": (9, 15, 33, 27, '783c272c3334333f3031302b', 'c6a7bb08a5770e73b279'),
    "primaries-on": (9, 19, 33, 27, '282a2f4b98d4edf9eed59b4c', '720d655308828afe922b'),
    "primaries": (0, 10, 82, 18, '21cce7968351212147ff6c21', 'f465751625724b482302'),
    "hdr-off": (9, 19, 33, 27, '2c475d3830742a28356a2572', '9c07d3cee34a6318616f'),
    "hdr-on": (9, 20, 33, 27, '2a2e2f3635ff3e305ee337f8', 'f3a66e291f795e253527'),
    "hdr": (0, 9, 82, 18, '21ccf5d6d6d6d6fe9e2147ff', '11398de37e54f89ea55e'),
    "curves-off": (9, 16, 33, 27, '282e577d6d34283737282827', '9a3cd7fb9f86fa08c557'),
    "curves-on": (9, 16, 33, 27, '3655d4fff8692e5c622b2b2c', 'a66bcdc2d6f58d716458'),
    "curves": (0, 12, 82, 18, '2178ffc6624e6b5a21dadd46', '2b23cbc0adcd66f7575f'),
    "qualifier-off": (9, 11, 33, 27, '2828282b486b7c57563f2639', '79ece62b3fd1748c4951'),
    "qualifier-on": (9, 12, 33, 27, '2a2d3a6ce1fb977a8433282e', '9a35da9ebd373413008a'),
    "qualifier": (0, 12, 82, 18, '216fffc161569dfe9f2121da', 'edec0d1849fb53fa1e6c'),
    "windows-off": (9, 5, 33, 27, '4674582e2a2d36473a32302b', '845710541041c3ab590c'),
    "windows-on": (9, 18, 33, 27, '27292d5f90a8f128f295948b', 'e2b38862c4b22161599e'),
    "windows": (0, 9, 82, 18, '21b2d624f07d3eff578ff525', '553abc64abd2a31cfbb4'),
    "tracker-off": (9, 15, 33, 27, '2828274979512a225d24294b', '718639986149788472f9'),
    "tracker-on": (9, 17, 33, 27, '2a2928282e64c59dff9ec867', 'b1fb05e44c8eda7d05f2'),
    "tracker": (0, 8, 82, 18, '212132ff86212121b7f7c663', '4444afbd8a320ed2836b'),
    "blur-off": (9, 14, 33, 27, '53697061422628387c828255', '33e0e4fd3d46daea4fc3'),
    "blur-on": (9, 14, 33, 27, 'c8eff9e5a0353170ffffffc3', 'f1808ccf964a561673b1'),
    "blur": (0, 12, 82, 18, '21ccda606495fea0217fff32', '38983982b7c6da23c94e'),
    "key-off": (9, 16, 33, 27, '7781818181818068342b292c', 'bc42da78141c9603415a'),
    "key-on": (9, 20, 33, 27, '33acf0ffa4555f6669696969', 'fbfe3ea5f0120b5f4508'),
    "key": (0, 10, 82, 18, '21cce237dae32c212dffebda', '92511cd8f683403df3d8'),
    "sizing-off": (9, 18, 33, 27, '6872724a2564226422642264', '1260a995bf5cdebdc3e5'),
    "sizing-on": (9, 17, 33, 27, '725f614d4537363536353635', '3c416f47e67651a15f7b'),
    "sizing": (0, 12, 82, 18, '59905b4a8aff6a21eea22176', 'ecfc9b900aa2f2e3fdef'),
    "circle": (17, 15, 64, 28, '2f2e367f732c2f2f2f2f4584', '7d3bec4ae9de42455861'),
    "soft": (7, 17, 57, 139, 'd5d5d754282bacdccecd4228', 'ba3876aacbc79058d9f3'),
    "linked": (24, 17, 89, 27, '28282828282828292f83efff', '5abbc98d8121c0acb287'),
}
