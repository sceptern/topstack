"""V106: which types are text. The rules on strings are about a std::string itself, by value or by reference. A std::wstring or std::u32string has other
characters (`static_cast<char>` would cut them), and adding to a std::string* moves the pointer."""
import re


def is_text(spelling) -> bool:
    """Is this canonical spelling a std::string, perhaps const, perhaps a reference?"""
    return re.sub(r"\bconst\b|&|\s|__cxx11::", "", spelling) == "std::basic_string<char>"
