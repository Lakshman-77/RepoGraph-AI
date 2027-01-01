"""Additional repository questions frozen before testing the revised assistant."""
PINS={
 "pallets/markupsafe":"4e111271b1494995708a9e878a10829b5e10c7ba",
 "sindresorhus/escape-string-regexp":"a7f7dabaf336bda98d2166848af15d9168b10bcf",
 "sindresorhus/pretty-ms":"a0410bb189906b25000fc118ce06ba84c07971c6",
 "sindresorhus/ts-extras":"ce1c164b52906b77dd76522f2c5ecef12b251087",
}
M="src/markupsafe/__init__.py"
J="index.js"
A="source/assert-defined.ts"
N="source/assert-never.ts"
CASES={
 "pallets/markupsafe":[
 ("generated","Explain escape_silent. What happens for None and other inputs?",[(r"None.*(?:empty|Markup\()|empty.*None",M,59),(r"\bescape\b",M,61)],r"returns None"),
 ("generated","Explain soft_str. What happens to an existing string?",[(r"unchanged|original|as.is|preserv|itself|same (?:string|object)|without (?:conversion|modification)",M,81),(r"str\(|convert.*string",M,79)],r"always converts")],
 "sindresorhus/escape-string-regexp":[
 ("generated","Explain escapeStringRegexp. What happens to non-string input and hyphens?",[(r"TypeError",J,3),(r"x2d",J,10)],r"returns null")],
 "sindresorhus/pretty-ms":[
 ("generated","Explain decimalDigits. How are fractions and NaN handled?",[(r"trunc",J,12),(r"defaultValue|default value",J,13),(r"NaN",J,11)],r"rounds up")],
 "sindresorhus/ts-extras":[
 ("generated","Explain assertDefined. How is a function-valued message handled?",[(r"TypeError",A,34),(r"message\(\)|(?:call|invok|execut).*message|message.*(?:call|invok|execut)",A,34)],r"throws a RangeError"),
 ("generated","Explain assertNever. What appears in the thrown error?",[(r"Unreachable",N,40),(r"describeValue",N,40)],r"TypeError")],
}
