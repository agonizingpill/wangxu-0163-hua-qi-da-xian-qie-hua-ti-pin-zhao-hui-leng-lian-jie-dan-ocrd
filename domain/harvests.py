"""整扎批次的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class HarvestsRecord:
    lot: str
    farm: str
    cultivar: str
    shade: str
    styles: list
    bundles: int
    expiry: int
    rev: int

    identity = 'lot'
    schema = """
CREATE TABLE IF NOT EXISTS "harvests" (
    "lot" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("lot")) > 0),
    "farm" TEXT NOT NULL CHECK(length(trim("farm")) > 0),
    "cultivar" TEXT NOT NULL CHECK(length(trim("cultivar")) > 0),
    "shade" TEXT NOT NULL CHECK(length(trim("shade")) > 0),
    "styles" TEXT NOT NULL CHECK(json_valid("styles") AND json_type("styles") = 'array'),
    "bundles" INTEGER NOT NULL,
    "expiry" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "harvests_farm" ON "harvests"("farm", "lot");
CREATE INDEX IF NOT EXISTS "harvests_cultivar" ON "harvests"("cultivar", "lot");
CREATE INDEX IF NOT EXISTS "harvests_shade" ON "harvests"("shade", "lot");
"""

    def __post_init__(self):
        self.lot = check('lot', self.lot, str)
        self.farm = check('farm', self.farm, str)
        self.cultivar = check('cultivar', self.cultivar, str)
        self.shade = check('shade', self.shade, str)
        self.styles = check('styles', self.styles, list)
        self.bundles = check('bundles', self.bundles, int)
        self.expiry = check('expiry', self.expiry, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.lot, 'different_record')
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
            self.lot,
            self.farm,
            self.cultivar,
            self.shade,
            encode(self.styles),
            self.bundles,
            self.expiry,
            self.rev,
        )
        db.execute('''
            INSERT INTO "harvests" ("lot", "farm", "cultivar", "shade", "styles", "bundles", "expiry", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("lot") DO UPDATE SET
                "farm" = excluded."farm",
                "cultivar" = excluded."cultivar",
                "shade" = excluded."shade",
                "styles" = excluded."styles",
                "bundles" = excluded."bundles",
                "expiry" = excluded."expiry",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            lot=row['lot'],
            farm=row['farm'],
            cultivar=row['cultivar'],
            shade=row['shade'],
            styles=decode(row['styles']),
            bundles=row['bundles'],
            expiry=row['expiry'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "harvests" WHERE "lot" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "harvests" ORDER BY "lot"')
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
        source = ' FROM "harvests" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "lot" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
