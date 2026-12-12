"""花期达 · 鲜切花替品召回与冷链截单。按命令和资源名称注册业务入口。"""
from domain import offer_handler
from domain import loadplan_handler
from domain import restrict_handler
from domain import source_handler
from domain import dispatch_handler

ACTIONS = {
    'offer': offer_handler,
    'loadplan': loadplan_handler,
    'restrict': restrict_handler,
    'source': source_handler,
    'dispatch': dispatch_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '花期达 · 鲜切花替品召回与冷链截单'
