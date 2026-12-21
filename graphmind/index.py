from functools import lru_cache

from neo4j import GraphDatabase, Query
from qdrant_client import QdrantClient
from qdrant_client import models as m

from .db import env
from .models import PROFILE, entities

collection = "gm_" + PROFILE[:16]


@lru_cache
def vectors():
    if env("QDRANT_URL") == ":memory:":
        return QdrantClient(location=":memory:")
    return QdrantClient(url=env("QDRANT_URL"), api_key=env("QDRANT_KEY"), timeout=30)


@lru_cache
def graph():
    return GraphDatabase.driver(
        env("NEO4J_URI"), auth=(env("NEO4J_USER", "neo4j"), env("NEO4J_PASSWORD"))
    )


def scope(**kw):
    return m.Filter(
        must=[
            m.FieldCondition(key=k, match=m.MatchValue(value=v)) for k, v in kw.items()
        ]
    )


def project(w, chunks):
    if env("QDRANT_URL"):
        q = vectors()
        if not q.collection_exists(collection):
            q.create_collection(
                collection,
                vectors_config=m.VectorParams(
                    size=len(chunks[0].vector), distance=m.Distance.COSINE
                ),
            )
            q.create_payload_index(collection, "w", m.PayloadSchemaType.KEYWORD)
        points = [
            m.PointStruct(
                id=c.id, vector=c.vector, payload=dict(w=w, doc=c.doc, build=c.build)
            )
            for c in chunks
        ]
        q.upsert(collection, points, wait=True)
        if len(q.retrieve(collection, [p.id for p in points])) != len(points):
            raise RuntimeError
    if env("NEO4J_URI"):
        rows = [
            dict(
                id=c.id,
                doc=c.doc,
                build=c.build,
                entities=list(entities(c)),
                facts=[
                    dict(a=a, p=p, b=b, start=start, end=end)
                    for a, p, b, start, end in c.facts
                ],
            )
            for c in chunks
        ]
        graph().execute_query(
            """
  UNWIND $rows AS r
  MERGE (c:Chunk {w:$w,id:r.id}) SET c.doc=r.doc,c.build=r.build
  FOREACH (key IN r.entities |
   MERGE (e:Entity {w:$w,key:key})
   MERGE (c)-[:MENTIONS {w:$w}]->(e))
  FOREACH (f IN r.facts |
   MERGE (a:Assertion {w:$w,chunk:r.id,start:f.start,end:f.end,p:f.p})
   SET a.subject=f.a,a.object=f.b,a.doc=r.doc,a.build=r.build
   MERGE (a)-[:SUPPORTED_BY {w:$w}]->(c)
   FOREACH (x IN CASE WHEN f.a IN r.entities THEN [f.a] ELSE [] END |
     MERGE (subject:Entity {w:$w,key:x})
     MERGE (a)-[:SUBJECT {w:$w}]->(subject))
   FOREACH (x IN CASE WHEN f.b IN r.entities THEN [f.b] ELSE [] END |
     MERGE (object:Entity {w:$w,key:x})
     MERGE (a)-[:OBJECT {w:$w}]->(object)))
  """,
            w=w,
            rows=rows,
        )


def cleanup(w, doc, build):
    if env("QDRANT_URL"):
        q = vectors()
        for col in q.get_collections().collections:
            if col.name.startswith("gm_"):
                q.delete(
                    col.name,
                    m.FilterSelector(filter=scope(w=w, doc=doc, build=build)),
                    wait=True,
                )
    if env("NEO4J_URI"):
        graph().execute_query(
            "MATCH (n {w:$w,doc:$doc,build:$build}) WHERE n:Chunk OR n:Assertion DETACH DELETE n",
            w=w,
            doc=doc,
            build=build,
        )
        graph().execute_query("MATCH (e:Entity {w:$w}) WHERE NOT (e)--() DELETE e", w=w)


def read_graph(w, cypher, **params):
    with graph().session() as session:
        return [r.data() for r in session.run(Query(cypher, timeout=4), w=w, **params)]


def predicates(w):
    return [
        r["predicate"]
        for r in read_graph(
            w, "MATCH (a:Assertion {w:$w}) RETURN DISTINCT a.p AS predicate LIMIT 256"
        )
    ]


def neighbors(w, keys, schema):
    rows = read_graph(
        w,
        """
    MATCH (e:Entity {w:$w})<-[link:SUBJECT|OBJECT]-(a:Assertion {w:$w})-[:SUPPORTED_BY {w:$w}]->(c:Chunk {w:$w})
    WHERE link.w=$w AND e.key IN $keys AND a.p IN $schema
    RETURN DISTINCT c.id AS id ORDER BY id LIMIT 120
    """,
        keys=sorted(keys)[:32],
        schema=schema[:256],
    )
    return [r["id"] for r in rows]
