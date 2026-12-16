"""PostgreSQL and pgvector. Every document operation uses a private collection."""

import json
import os

import psycopg
from psycopg.rows import dict_row


def connect():
    return psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=10
    )


def initialize():
    with connect() as db:
        db.execute("""
        CREATE EXTENSION IF NOT EXISTS vector;
        CREATE TABLE IF NOT EXISTS atlas_files (
            id serial PRIMARY KEY, name text NOT NULL, digest text NOT NULL,
            collection text NOT NULL, model text NOT NULL, created timestamptz DEFAULT now(),
            UNIQUE(collection,digest,model));
        CREATE TABLE IF NOT EXISTS atlas_parts (
            doc int REFERENCES atlas_files ON DELETE CASCADE,
            ordinal int, page int NOT NULL, passage text NOT NULL,
            embedding vector NOT NULL, PRIMARY KEY(doc, ordinal));
        """)


def catalog(model, owner):
    with connect() as db:
        db.execute(
            "DELETE FROM atlas_files WHERE created < now() - interval '24 hours'"
        )
        return db.execute(
            """
            SELECT id,name,count(*) AS chunks FROM atlas_files JOIN atlas_parts ON doc=id
            WHERE model=%s AND collection=%s GROUP BY id ORDER BY id DESC""",
            (model, owner),
        ).fetchall()


def clear(owner):
    with connect() as db:
        db.execute("DELETE FROM atlas_files WHERE collection=%s", (owner,))


def save(name, digest, model, chunks, vectors, owner):
    with connect() as db:
        row = db.execute(
            """
            INSERT INTO atlas_files(name,digest,model,collection) VALUES(%s,%s,%s,%s)
            ON CONFLICT DO NOTHING RETURNING id""",
            (name, digest, model, owner),
        ).fetchone()
        if not row:
            return None
        with db.cursor() as cur:
            cur.executemany(
                "INSERT INTO atlas_parts VALUES(%s,%s,%s,%s,%s::vector)",
                [
                    (row["id"], i, page, body, json.dumps(vec))
                    for i, ((page, body), vec) in enumerate(
                        zip(chunks, vectors, strict=True), 1
                    )
                ],
            )
        return row["id"]


def search(model, vector, doc, k, owner):
    with connect() as db:
        return db.execute(
            """
          SELECT name,doc,page,ordinal,passage,1-(embedding <=> %s::vector) AS score
          FROM atlas_parts JOIN atlas_files ON doc=id
          WHERE model=%s AND collection=%s AND (%s::int IS NULL OR doc=%s)
          AND created >= now() - interval '24 hours'
          ORDER BY score DESC,doc,ordinal LIMIT %s
          """,
            (json.dumps(vector), model, owner, doc, doc, k),
        ).fetchall()


def sample(model, doc, owner):
    # Spread summary excerpts across the collection, including the first and last chunks.
    with connect() as db:
        return db.execute(
            """
          WITH ranked AS (SELECT name,doc,page,ordinal,passage,
            row_number() OVER (ORDER BY doc,ordinal) AS pos,count(*) OVER () AS total
            FROM atlas_parts JOIN atlas_files ON doc=id
            WHERE model=%s AND collection=%s AND (%s::int IS NULL OR doc=%s)
            AND created >= now() - interval '24 hours')
          SELECT name,doc,page,ordinal,passage FROM ranked
          WHERE total<=8 OR EXISTS(SELECT 1 FROM generate_series(0,7) g
            WHERE pos=1+round(g*(total-1)/7.0)) ORDER BY pos
          """,
            (model, owner, doc, doc),
        ).fetchall()


def exists(digest, model, owner):
    with connect() as db:
        return (
            db.execute(
                "SELECT 1 FROM atlas_files WHERE digest=%s AND model=%s AND collection=%s",
                (digest, model, owner),
            ).fetchone()
            is not None
        )
