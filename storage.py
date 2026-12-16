"""Exact cosine retrieval for unit-length vectors in PostgreSQL."""

import os

import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def initialize():
    with connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id serial PRIMARY KEY, name text NOT NULL, digest text NOT NULL,
            model text NOT NULL, UNIQUE(digest, model));
        CREATE TABLE IF NOT EXISTS chunks (
            doc int REFERENCES documents ON DELETE CASCADE,
            ordinal int, page int NOT NULL, passage text NOT NULL,
            embedding double precision[] NOT NULL, PRIMARY KEY(doc, ordinal));
        """)


def catalog(model):
    with connect() as db:
        return db.execute(
            """
            SELECT id,name,count(*) AS chunks FROM documents JOIN chunks ON doc=id
            WHERE model=%s GROUP BY id ORDER BY id DESC""",
            (model,),
        ).fetchall()


def save(name, digest, model, chunks, vectors):
    with connect() as db:
        row = db.execute(
            """
            INSERT INTO documents(name,digest,model) VALUES(%s,%s,%s)
            ON CONFLICT DO NOTHING RETURNING id""",
            (name, digest, model),
        ).fetchone()
        if not row:
            return None
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks VALUES(%s,%s,%s,%s,%s)",
                [
                    (row["id"], i, page, body, vec)
                    for i, ((page, body), vec) in enumerate(
                        zip(chunks, vectors, strict=True), 1
                    )
                ],
            )
        return row["id"]


def search(model, vector, doc, k):
    with connect() as db:
        return db.execute(
            """
            SELECT name,doc,page,ordinal,passage,
              (SELECT sum(x*y) FROM unnest(embedding,%s::float8[]) AS v(x,y)) AS score
            FROM chunks JOIN documents ON doc=id
            WHERE model=%s AND (%s::int IS NULL OR doc=%s)
            ORDER BY score DESC,doc,ordinal LIMIT %s
            """,
            (vector, model, doc, doc, k),
        ).fetchall()


def exists(digest, model):
    with connect() as db:
        return (
            db.execute(
                "SELECT 1 FROM documents WHERE digest=%s AND model=%s", (digest, model)
            ).fetchone()
            is not None
        )
