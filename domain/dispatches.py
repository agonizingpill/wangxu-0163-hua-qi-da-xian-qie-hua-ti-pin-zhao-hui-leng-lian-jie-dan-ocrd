"""出库截单的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class DispatchesRecord:
    ticket: str
    request_id: str
    lot: str
    minute: int
    loaded: int
    rev: int

    identity = 'ticket'
    schema = """
CREATE TABLE IF NOT EXISTS "dispatches" (
    "ticket" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("ticket")) > 0),
    "request_id" TEXT NOT NULL CHECK(length(trim("request_id")) > 0),
    "lot" TEXT NOT NULL CHECK(length(trim("lot")) > 0),
    "minute" INTEGER NOT NULL,
    "loaded" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "dispatches_request_id" ON "dispatches"("request_id", "ticket");
CREATE INDEX IF NOT EXISTS "dispatches_lot" ON "dispatches"("lot", "ticket");
"""

    def __post_init__(self):
        self.ticket = check('ticket', self.ticket, str)
        self.request_id = check('request_id', self.request_id, str)
        self.lot = check('lot', self.lot, str)
        self.minute = check('minute', self.minute, int)
        self.loaded = check('loaded', self.loaded, int)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.ticket, 'different_record')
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
            self.ticket,
            self.request_id,
            self.lot,
            self.minute,
            self.loaded,
            self.rev,
        )
        db.execute('''
            INSERT INTO "dispatches" ("ticket", "request_id", "lot", "minute", "loaded", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("ticket") DO UPDATE SET
                "request_id" = excluded."request_id",
                "lot" = excluded."lot",
                "minute" = excluded."minute",
                "loaded" = excluded."loaded",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            ticket=row['ticket'],
            request_id=row['request_id'],
            lot=row['lot'],
            minute=row['minute'],
            loaded=row['loaded'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "dispatches" WHERE "ticket" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "dispatches" ORDER BY "ticket"')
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
        source = ' FROM "dispatches" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "ticket" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
