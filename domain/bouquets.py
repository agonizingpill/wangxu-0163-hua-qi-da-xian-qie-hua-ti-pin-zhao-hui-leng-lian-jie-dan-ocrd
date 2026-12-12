"""替花融合召回的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class BouquetsRecord:
    request_id: str
    city: str
    cultivar: str
    shade: str
    style: str
    need: int
    minute: int
    deadline: int
    lots: list
    plans: dict
    rev: int

    identity = 'request_id'
    schema = """
CREATE TABLE IF NOT EXISTS "bouquets" (
    "request_id" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("request_id")) > 0),
    "city" TEXT NOT NULL CHECK(length(trim("city")) > 0),
    "cultivar" TEXT NOT NULL CHECK(length(trim("cultivar")) > 0),
    "shade" TEXT NOT NULL CHECK(length(trim("shade")) > 0),
    "style" TEXT NOT NULL CHECK(length(trim("style")) > 0),
    "need" INTEGER NOT NULL,
    "minute" INTEGER NOT NULL,
    "deadline" INTEGER NOT NULL,
    "lots" TEXT NOT NULL CHECK(json_valid("lots") AND json_type("lots") = 'array'),
    "plans" TEXT NOT NULL CHECK(json_valid("plans") AND json_type("plans") = 'object'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "bouquets_city" ON "bouquets"("city", "request_id");
CREATE INDEX IF NOT EXISTS "bouquets_cultivar" ON "bouquets"("cultivar", "request_id");
CREATE INDEX IF NOT EXISTS "bouquets_shade" ON "bouquets"("shade", "request_id");
CREATE INDEX IF NOT EXISTS "bouquets_style" ON "bouquets"("style", "request_id");
"""

    def __post_init__(self):
        self.request_id = check('request_id', self.request_id, str)
        self.city = check('city', self.city, str)
        self.cultivar = check('cultivar', self.cultivar, str)
        self.shade = check('shade', self.shade, str)
        self.style = check('style', self.style, str)
        self.need = check('need', self.need, int)
        self.minute = check('minute', self.minute, int)
        self.deadline = check('deadline', self.deadline, int)
        self.lots = check('lots', self.lots, list)
        self.plans = check('plans', self.plans, dict)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.request_id, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.request_id,
            self.city,
            self.cultivar,
            self.shade,
            self.style,
            self.need,
            self.minute,
            self.deadline,
            encode(self.lots),
            encode(self.plans),
            self.rev,
        )
        db.execute('''
            INSERT INTO "bouquets" ("request_id", "city", "cultivar", "shade", "style", "need", "minute", "deadline", "lots", "plans", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("request_id") DO UPDATE SET
                "city" = excluded."city",
                "cultivar" = excluded."cultivar",
                "shade" = excluded."shade",
                "style" = excluded."style",
                "need" = excluded."need",
                "minute" = excluded."minute",
                "deadline" = excluded."deadline",
                "lots" = excluded."lots",
                "plans" = excluded."plans",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            request_id=row['request_id'],
            city=row['city'],
            cultivar=row['cultivar'],
            shade=row['shade'],
            style=row['style'],
            need=row['need'],
            minute=row['minute'],
            deadline=row['deadline'],
            lots=decode(row['lots']),
            plans=decode(row['plans']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "bouquets" WHERE "request_id" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "bouquets" ORDER BY "request_id"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "bouquets" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "request_id" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
