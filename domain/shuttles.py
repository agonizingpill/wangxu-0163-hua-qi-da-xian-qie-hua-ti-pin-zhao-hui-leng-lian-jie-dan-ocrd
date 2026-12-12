"""冷链装载窗的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ShuttlesRecord:
    van: str
    farm: str
    city: str
    cutoff: int
    arrival: int
    space: int
    rev: int

    identity = 'van'
    schema = """
CREATE TABLE IF NOT EXISTS "shuttles" (
    "van" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("van")) > 0),
    "farm" TEXT NOT NULL CHECK(length(trim("farm")) > 0),
    "city" TEXT NOT NULL CHECK(length(trim("city")) > 0),
    "cutoff" INTEGER NOT NULL,
    "arrival" INTEGER NOT NULL,
    "space" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "shuttles_farm" ON "shuttles"("farm", "van");
CREATE INDEX IF NOT EXISTS "shuttles_city" ON "shuttles"("city", "van");
"""

    def __post_init__(self):
        self.van = check('van', self.van, str)
        self.farm = check('farm', self.farm, str)
        self.city = check('city', self.city, str)
        self.cutoff = check('cutoff', self.cutoff, int)
        self.arrival = check('arrival', self.arrival, int)
        self.space = check('space', self.space, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.van, 'different_record')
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
            self.van,
            self.farm,
            self.city,
            self.cutoff,
            self.arrival,
            self.space,
            self.rev,
        )
        db.execute('''
            INSERT INTO "shuttles" ("van", "farm", "city", "cutoff", "arrival", "space", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("van") DO UPDATE SET
                "farm" = excluded."farm",
                "city" = excluded."city",
                "cutoff" = excluded."cutoff",
                "arrival" = excluded."arrival",
                "space" = excluded."space",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            van=row['van'],
            farm=row['farm'],
            city=row['city'],
            cutoff=row['cutoff'],
            arrival=row['arrival'],
            space=row['space'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "shuttles" WHERE "van" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "shuttles" ORDER BY "van"')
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
        source = ' FROM "shuttles" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "van" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
