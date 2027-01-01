"""Hand-labeled function retrieval questions. Labels are independent of query results."""
import json
from pathlib import Path

# Each row gives the intent, question and expected fully qualified functions.
def cases(repo, sha, prefix, rows):
    return dict(repository=repo, commit=sha, questions=[
        dict(group=group, question=text, labels=[prefix+n for n in names.split()])
        for group, text, names in rows])


REQUESTS = cases("psf/requests", "76dfda3dbbe33933fa68700320ad889a3b97aa6a", "requests.", [
    ("definition", "Where is requote_uri defined?", "utils.requote_uri"),
    ("definition", "Locate the definition of request()", "api.request"),
    ("concept", "Extract username and password from a URL", "utils.get_auth_from_url"),
    ("concept", "Guess the encoding of JSON bytes", "utils.guess_json_utf"),
    ("concept", "Convert a cookie jar into a dictionary", "utils.dict_from_cookiejar"),
    ("concept", "Which helper picks a proxy for a given URL?", "utils.select_proxy"),
    ("dependency", "What directly calls create_cookie?", "cookies.morsel_to_cookie cookies.cookiejar_from_dict"),
    ("dependency", "What does merge_hooks call directly and indirectly?", "sessions.merge_setting utils.to_key_val_list"),
    ("dependency", "Which helpers are invoked by merge_cookies?", "cookies.cookiejar_from_dict cookies.create_cookie"),
    ("dependency", "Which function relies on default_user_agent?", "utils.default_headers"),
    ("impact", "What might break if I change create_cookie?", "cookies.morsel_to_cookie cookies.cookiejar_from_dict cookies.merge_cookies utils.add_dict_to_cookiejar"),
    ("impact", "What is the impact of renaming default_user_agent?", "utils.default_headers"),
])

DOTENV = cases("theskumar/python-dotenv", "4fbc6ff07215367ece731006855e732d1405992c", "dotenv.", [
    ("definition", "Show me the source of load_dotenv", "main.load_dotenv"),
    ("definition", "Where is parse_binding implemented?", "parser.parse_binding"),
    ("concept", "Find a configuration file by walking up parent directories", "main.find_dotenv"),
    ("concept", "Remove an existing key from an env file", "main.unset_key"),
    ("concept", "Read an env file as a dictionary without changing the environment", "main.dotenv_values"),
    ("concept", "Execute a command with extra environment variables", "cli.run_command"),
    ("dependency", "Which functions are called by parse_value?", "parser.decode_escapes parser.parse_unquoted_value"),
    ("dependency", "Who calls parse_binding directly?", "parser.parse_stream"),
    ("dependency", "List the direct dependencies of find_dotenv", "main._is_file_or_fifo main._walk_to_root"),
    ("dependency", "Which routines rely on parse_key?", "parser.parse_binding parser.parse_stream"),
    ("impact", "What could be affected by a change to decode_escapes?", "parser.parse_value parser.parse_binding"),
    ("impact", "Who would be impacted if I refactor parse_unquoted_value?", "parser.parse_value parser.parse_binding"),
])

TOMLI = cases("hukkin/tomli", "43a86ade8b795c6ef9b4ec53372a607cd1ed426f", "tomli.", [
    ("definition", "Where is parse_inline_table declared?", "_parser.parse_inline_table"),
    ("definition", "Show the source of match_to_datetime", "_re.match_to_datetime"),
    ("concept", "Read a TOML document from a binary file object", "_parser.load"),
    ("concept", "Check whether a code point is a valid Unicode scalar", "_parser.is_unicode_scalar_value"),
    ("concept", "Convert a matched numeric literal into a number", "_re.match_to_number"),
    ("concept", "Build a timezone from an hour and minute offset", "_re.cached_tz"),
    ("dependency", "What calls skip_comment directly?", "_parser.loads _parser.skip_comments_and_array_ws"),
    ("dependency", "Which helpers does parse_hex_char invoke?", "_parser.is_unicode_scalar_value"),
    ("dependency", "Which functions directly depend on parse_key_part?", "_parser.parse_key"),
    ("dependency", "What does parse_basic_str_escape_multiline call within two hops?", "_parser.parse_basic_str_escape _parser.skip_chars _parser.parse_hex_char"),
    ("impact", "What might break if I modify is_unicode_scalar_value?", "_parser.parse_hex_char _parser.parse_basic_str_escape"),
    ("impact", "Which functions are impacted if I refactor cached_tz?", "_re.match_to_datetime _parser.parse_value"),
])
