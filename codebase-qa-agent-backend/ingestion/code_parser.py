"""
ingestion/code_parser.py
------------------------
Parses Python files using the built-in `ast` module.
Extracts:
  - Functions (name, docstring, source code, line numbers)
  - Classes (name, docstring, methods)
  - Imports (what each file imports from where)


This data feeds into TWO downstream stores:
  1. FAISS  — code chunks are embedded for semantic search
  2. Neo4j  — imports/calls become graph edges


Concepts practiced:
  - Python AST traversal
  - Structured data extraction from source code
"""


import ast
import textwrap
from dataclasses import dataclass, field
from typing import Optional




# ---------------------------------------------------------------------------
# Data classes — clean containers for extracted info
# ---------------------------------------------------------------------------


@dataclass
class FunctionInfo:
    name: str
    docstring: str
    source_code: str
    start_line: int
    end_line: int
    file_path: str




@dataclass
class ClassInfo:
    name: str
    docstring: str
    methods: list[str]          # method names only
    start_line: int
    file_path: str




@dataclass
class ImportInfo:
    file_path: str
    imported_module: str        # e.g. "os", "langchain.chat_models"
    imported_names: list[str]   # e.g. ["ChatOpenAI"] or [] for plain imports




@dataclass
class ParsedFile:
    file_path: str
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo]     = field(default_factory=list)
    imports: list[ImportInfo]    = field(default_factory=list)
    raw_source: str              = ""




# ---------------------------------------------------------------------------
# Core parser
# ---------------------------------------------------------------------------


def parse_python_file(file_path: str) -> Optional[ParsedFile]:
    """
    Parses a single .py file and returns a ParsedFile object.
    Returns None if the file can't be parsed (syntax errors, encoding issues).
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            source = f.read()
    except Exception as e:
        print(f"[code_parser] Cannot read {file_path}: {e}")
        return None


    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        print(f"[code_parser] Syntax error in {file_path}: {e}")
        return None


    parsed = ParsedFile(file_path=file_path, raw_source=source)
    source_lines = source.splitlines()


    for node in ast.walk(tree):


        # ── Functions ──────────────────────────────────────────────────────
        if isinstance(node, ast.FunctionDef):
            docstring = ast.get_docstring(node) or ""
            # Extract the raw source lines for this function
            fn_lines = source_lines[node.lineno - 1 : node.end_lineno]
            fn_source = textwrap.dedent("\n".join(fn_lines))


            parsed.functions.append(FunctionInfo(
                name        = node.name,
                docstring   = docstring,
                source_code = fn_source,
                start_line  = node.lineno,
                end_line    = node.end_lineno,
                file_path   = file_path,
            ))


        # ── Classes ────────────────────────────────────────────────────────
        elif isinstance(node, ast.ClassDef):
            docstring = ast.get_docstring(node) or ""
            methods = [
                n.name for n in ast.walk(node)
                if isinstance(n, ast.FunctionDef)
            ]
            parsed.classes.append(ClassInfo(
                name       = node.name,
                docstring  = docstring,
                methods    = methods,
                start_line = node.lineno,
                file_path  = file_path,
            ))


        # ── Imports ────────────────────────────────────────────────────────
        elif isinstance(node, ast.Import):
            for alias in node.names:
                parsed.imports.append(ImportInfo(
                    file_path        = file_path,
                    imported_module  = alias.name,
                    imported_names   = [],
                ))


        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names  = [alias.name for alias in node.names]
            parsed.imports.append(ImportInfo(
                file_path       = file_path,
                imported_module = module,
                imported_names  = names,
            ))


    return parsed




def parse_repo(python_files: list[str]) -> list[ParsedFile]:
    """
    Parses all .py files in a repo. Returns list of ParsedFile objects.
    Skips files that fail to parse.
    """
    results = []
    for path in python_files:
        parsed = parse_python_file(path)
        if parsed:
            results.append(parsed)
    print(f"[code_parser] Parsed {len(results)}/{len(python_files)} files successfully.")
    return results




def parsed_file_to_chunks(parsed: ParsedFile) -> list[dict]:
    """
    Converts a ParsedFile into a list of text chunks ready for embedding.
    Each chunk is a dict with keys: text, metadata.


    Chunk strategy:
      - One chunk per function  (name + docstring + source)
      - One chunk per class     (name + docstring + method list)
      - One fallback chunk for the whole file if no functions/classes found


    This is what gets stored in FAISS.
    """
    chunks = []


    for fn in parsed.functions:
        text = f"Function: {fn.name}\nFile: {fn.file_path}\n"
        if fn.docstring:
            text += f"Docstring: {fn.docstring}\n"
        text += f"Source:\n{fn.source_code}"


        chunks.append({
            "text": text,
            "metadata": {
                "type": "function",
                "name": fn.name,
                "file": fn.file_path,
                "start_line": fn.start_line,
            }
        })


    for cls in parsed.classes:
        text = (
            f"Class: {cls.name}\nFile: {cls.file_path}\n"
            f"Methods: {', '.join(cls.methods)}\n"
        )
        if cls.docstring:
            text += f"Docstring: {cls.docstring}"


        chunks.append({
            "text": text,
            "metadata": {
                "type": "class",
                "name": cls.name,
                "file": cls.file_path,
                "methods": cls.methods,
            }
        })


    # Fallback: if file has no functions or classes, index its raw source
    if not parsed.functions and not parsed.classes and parsed.raw_source.strip():
        chunks.append({
            "text": f"File: {parsed.file_path}\n\n{parsed.raw_source[:2000]}",
            "metadata": {
                "type": "file",
                "file": parsed.file_path,
            }
        })


    return chunks




if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else __file__
    result = parse_python_file(path)
    if result:
        print(f"\nFunctions found: {[f.name for f in result.functions]}")
        print(f"Classes found:   {[c.name for c in result.classes]}")
        print(f"Imports found:   {len(result.imports)}")
        chunks = parsed_file_to_chunks(result)
        print(f"Chunks created:  {len(chunks)}")



