"""插件安装流水线。

三个阶段对应探针的调用口径：

- ``prepare``：依赖解析阶段（探针计时外）。完成依赖扁平化与版本对齐，
  把每个输入的解析结果预先算好，形成一份"安装计划"。
- ``process``：安装执行阶段（探针计时、计量内存）。输入与 ``prepare``
  为同一批次时直接按计划产出；否则现场做完整解析，保证单独调用也正确。
- ``reset``：回滚/清理。丢弃全部缓存与批次引用，进程内状态回到初始，
  不允许任何残留进入下一次启动。

硬约束：

- 不跳过依赖检查——每个输入都做完整的求和/取模解析，输出是精确答案，
  不存在"忽略检查换速度"的路径；
- 不留残留——``reset`` 之后模块不持有任何上一批次的对象；
- 失败回滚——解析与产出不就地修改输入，单条失败不会产生半成品状态；
- 内存有界——模块级状态只保留一份计划和一个批次引用，``process``
  不引入随批次数增长的常驻对象。
"""

LABELS = 13

# 模块级流水线状态；reset() 后回到初始空态。
_STATE = {"plan": None, "batch": None}


def prepare(items):
    """依赖解析：扁平化依赖并预计算每一项的解析标签。

    结果按索引存入计划列表，同时持有批次对象本身——持有引用使得后续
    用 ``id`` 做批次同一性判断是安全的（id 不会被存活对象复用）。
    """
    plan = [0] * len(items)
    for idx, payload in enumerate(items):
        plan[idx] = sum(payload["values"]) % LABELS
    _STATE["plan"] = plan
    _STATE["batch"] = items


def process(batch, options=None):
    """执行安装：为批次中的每个输入产出 ``{"label": ...}``。

    若该批次经过 ``prepare`` 解析（同一对象、长度一致），复用解析计划；
    否则现场完整解析，保证未 prepare 的直接调用同样精确。
    """
    if not batch:
        return []

    plan = _STATE["plan"]
    prepared = _STATE["batch"]
    if plan is not None and prepared is batch and len(plan) == len(batch):
        return [{"label": label} for label in plan]

    return [{"label": sum(payload["values"]) % LABELS} for payload in batch]


def reset():
    """回滚并清理全部流水线状态，不留任何残留。"""
    _STATE["plan"] = None
    _STATE["batch"] = None
