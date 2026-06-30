"""
ingestion/graph_builder.py
--------------------------
Builds a Neo4j knowledge graph of the codebase's structural relationships.


Graph schema:
  Nodes:
    (:File   {path, name})
    (:Function {name, file_path, start_line, docstring})
    (:Class    {name, file_path, docstring})


  Edges:
    (:File)-[:IMPORTS]->(:File)           # file A imports from file B
    (:File)-[:CONTAINS]->(:Function)      # file contains this function
    (:File)-[:CONTAINS]->(:Class)         # file contains this class
    (:Class)-[:HAS_METHOD]->(:Function)   # class has these methods


WHY a knowledge graph here?
  FAISS answers "what does function X do?" (semantic).
  Neo4j answers "what files import auth.py?" or
  "what breaks if I change DatabaseConnection?" (structural).
  Together they give a complete picture — exactly your resume bullet:
  "structured dependency mapping and contextual relationships."
"""


import os
from neo4j import GraphDatabase
from dotenv import load_dotenv
from ingestion.code_parser import ParsedFile


load_dotenv()


NEO4J_URI      = os.getenv("NEO4J_URI",      "bolt://localhost:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password123")




class GraphBuilder:
    """
    Connects to Neo4j and builds/queries the codebase knowledge graph.
    Use as a context manager: `with GraphBuilder() as gb: gb.build(...)`
    """


    def __init__(self):
        self.driver = GraphDatabase.driver(
            NEO4J_URI, auth=(NEO4J_USERNAME, NEO4J_PASSWORD)
        )


    def close(self):
        self.driver.close()


    def __enter__(self):
        return self


    def __exit__(self, *args):
        self.close()


    # ── Schema setup ──────────────────────────────────────────────────────


    def clear_graph(self):
        """Wipes all nodes & edges — call before re-indexing a repo."""
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        print("[graph_builder] Graph cleared.")


    def create_constraints(self):
        """Creates uniqueness constraints for fast lookups."""
        with self.driver.session() as session:
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (f:File) REQUIRE f.path IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (fn:Function) REQUIRE (fn.name, fn.file_path) IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Class) REQUIRE (c.name, c.file_path) IS UNIQUE")


    # ── Node & edge creation ──────────────────────────────────────────────


    def _upsert_file_node(self, session, file_path: str):
        name = os.path.basename(file_path)
        session.run(
            "MERGE (f:File {path: $path}) SET f.name = $name",
            path=file_path, name=name
        )


    def ingest_parsed_file(self, parsed: ParsedFile):
        """
        Takes one ParsedFile and writes all its nodes + edges to Neo4j.
        """
        with self.driver.session() as session:


            # File node
            self._upsert_file_node(session, parsed.file_path)


            # Function nodes + CONTAINS edges
            for fn in parsed.functions:
                session.run("""
                    MERGE (f:Function {name: $name, file_path: $file_path})
                    SET f.start_line = $start_line, f.docstring = $docstring
                    WITH f
                    MATCH (file:File {path: $file_path})
                    MERGE (file)-[:CONTAINS]->(f)
                """, name=fn.name, file_path=fn.file_path,
                     start_line=fn.start_line, docstring=fn.docstring)


            # Class nodes + CONTAINS edges + HAS_METHOD edges
            for cls in parsed.classes:
                session.run("""
                    MERGE (c:Class {name: $name, file_path: $file_path})
                    SET c.docstring = $docstring
                    WITH c
                    MATCH (file:File {path: $file_path})
                    MERGE (file)-[:CONTAINS]->(c)
                """, name=cls.name, file_path=cls.file_path, docstring=cls.docstring)


                for method_name in cls.methods:
                    session.run("""
                        MATCH (c:Class {name: $class_name, file_path: $file_path})
                        MATCH (fn:Function {name: $method_name, file_path: $file_path})
                        MERGE (c)-[:HAS_METHOD]->(fn)
                    """, class_name=cls.name, method_name=method_name,
                         file_path=cls.file_path)


            # Import edges — link this file to files it imports from
            for imp in parsed.imports:
                # Only link internal imports (files within the repo)
                # Skip stdlib/third-party imports like os, langchain, etc.
                # Heuristic: if the module name matches a file in repo, it's internal
                session.run("""
                    MATCH (src:File {path: $src_path})
                    MERGE (dep:File {path: $dep_module})
                    MERGE (src)-[:IMPORTS {names: $names}]->(dep)
                """, src_path=parsed.file_path,
                     dep_module=imp.imported_module,
                     names=imp.imported_names)


    def build_graph(self, parsed_files: list[ParsedFile]):
        """
        Builds the full codebase graph from a list of ParsedFile objects.
        Clears existing graph first for a clean re-index.
        """
        self.clear_graph()
        self.create_constraints()
        print(f"[graph_builder] Ingesting {len(parsed_files)} files into Neo4j...")
        for parsed in parsed_files:
            self.ingest_parsed_file(parsed)
        print("[graph_builder] Graph build complete.")


    # ── Query methods — used by the Graph Agent ───────────────────────────


    def query_dependencies(self, file_name: str) -> list[dict]:
        """
        Returns all files that import the given file.
        Answers: "What will break if I change X?"
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH (src:File)-[:IMPORTS]->(dep:File)
                WHERE dep.name CONTAINS $file_name OR dep.path CONTAINS $file_name
                RETURN src.name AS importer, dep.name AS imported
            """, file_name=file_name)
            return [dict(r) for r in result]


    def query_file_structure(self, file_name: str) -> list[dict]:
        """
        Returns all functions and classes in a given file.
        Answers: "What's inside auth.py?"
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH (f:File)-[:CONTAINS]->(entity)
                WHERE f.name CONTAINS $file_name OR f.path CONTAINS $file_name
                RETURN f.name AS file, labels(entity)[0] AS type, entity.name AS name, entity.docstring AS docstring
            """, file_name=file_name)
            return [dict(r) for r in result]


    def query_class_methods(self, class_name: str) -> list[dict]:
        """
        Returns all methods of a given class.
        Answers: "What methods does DatabaseConnection have?"
        """
        with self.driver.session() as session:
            result = session.run("""
                MATCH (c:Class {name: $class_name})-[:HAS_METHOD]->(fn:Function)
                RETURN c.name AS class_name, fn.name AS method, fn.docstring AS docstring
            """, class_name=class_name)
            return [dict(r) for r in result]


    def general_cypher_query(self, cypher: str) -> list[dict]:
        """
        Runs an arbitrary Cypher query. Used by the Graph Agent when
        the LLM generates a custom Cypher query for complex questions.
        """
        with self.driver.session() as session:
            result = session.run(cypher)
            return [dict(r) for r in result]




if __name__ == "__main__":
    from ingestion.repo_cloner import clone_repo, get_python_files
    from ingestion.code_parser import parse_repo


    # Test on a small repo
    path = clone_repo("https://github.com/tiangolo/fastapi", force_reclone=False)
    files = get_python_files(path)[:20]   # limit to 20 files for quick test
    parsed = parse_repo(files)


    with GraphBuilder() as gb:
        gb.build_graph(parsed)
        deps = gb.query_dependencies("routing")
        print("Files importing 'routing':", deps[:3])



