"""目的地禁售的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class EmbargoesRecord:
    notice: str
    farm: str
    city: str
    cultivar: str
    barred: bool
    reason: str
    rev: int

    identity = 'notice'
    schema = """
CREATE TABLE IF NOT EXISTS "embargoes" (
    "notice" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("notice")) > 0),
    "farm" TEXT NOT NULL CHECK(length(trim("farm")) > 0),
    "city" TEXT NOT NULL CHECK(length(trim("city")) > 0),
    "cultivar" TEXT NOT NULL CHECK(length(trim("cultivar")) > 0),
    "barred" INTEGER NOT NULL CHECK("barred" IN (0, 1)),
    "reason" TEXT NOT NULL CHECK(length(trim("reason")) > 0),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "embargoes_farm" ON "embargoes"("farm", "notice");
CREATE INDEX IF NOT EXISTS "embargoes_city" ON "embargoes"("city", "notice");
CREATE INDEX IF NOT EXISTS "embargoes_cultivar" ON "embargoes"("cultivar", "notice");
CREATE INDEX IF NOT EXISTS "embargoes_reason" ON "embargoes"("reason", "notice");
"""

    def __post_init__(self):
        self.notice = check('notice', self.notice, str)
        self.farm = check('farm', self.farm, str)
        self.city = check('city', self.city, str)
        self.cultivar = check('cultivar', self.cultivar, str)
        self.barred = check('barred', self.barred, bool)
        self.reason = check('reason', self.reason, str)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.notice, 'different_record')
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
            self.notice,
            self.farm,
            self.city,
            self.cultivar,
            self.barred,
            self.reason,
            self.rev,
        )
        db.execute('''
            INSERT INTO "embargoes" ("notice", "farm", "city", "cultivar", "barred", "reason", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("notice") DO UPDATE SET
                "farm" = excluded."farm",
                "city" = excluded."city",
                "cultivar" = excluded."cultivar",
                "barred" = excluded."barred",
                "reason" = excluded."reason",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            notice=row['notice'],
            farm=row['farm'],
            city=row['city'],
            cultivar=row['cultivar'],
            barred=bool(row['barred']),
            reason=row['reason'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "embargoes" WHERE "notice" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "embargoes" ORDER BY "notice"')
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
        source = ' FROM "embargoes" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "notice" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
