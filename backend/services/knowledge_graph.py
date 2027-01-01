from sqlmodel import Session, select

from ..models import ClassSession, Course, KnowledgePoint, Material, ReviewClue, Slide
from ..models.schemas import KnowledgeGraphEdge, KnowledgeGraphNode, KnowledgeGraphResponse


def _normalize(value: str) -> str:
    return "".join(value.casefold().split())


OS_NODES = [
    {
        "key": "process", "label": "进程", "kind": "root", "level": 0, "order": 0,
        "description": "程序在计算机上的一次执行过程，是资源分配与调度的基本对象。",
        "terms": ["What is a Process?", "Processes"],
    },
    {
        "key": "basics", "label": "进程基础", "kind": "group", "level": 1, "order": 0,
        "description": "从程序到进程：组成、内存结构、状态和用于管理进程的 PCB。",
        "terms": ["Process Concept", "Process Structure in Memory", "Process State", "Process Control Block"],
    },
    {
        "key": "scheduling", "label": "调度与切换", "kind": "group", "level": 1, "order": 1,
        "description": "CPU 如何在多个进程间分配，以及切换进程时需要保存哪些现场。",
        "terms": ["Process Scheduling", "Context Switch"],
    },
    {
        "key": "lifecycle", "label": "进程生命周期", "kind": "group", "level": 1, "order": 2,
        "description": "进程的创建、父子关系和终止方式。",
        "terms": ["Operations on Processes", "Process Creation", "Process Termination"],
    },
    {
        "key": "ipc", "label": "进程通信", "kind": "group", "level": 1, "order": 3,
        "description": "合作进程之间如何交换信息、同步动作。",
        "terms": ["Interprocess Communication", "IPC Communication Models"],
    },
    {
        "key": "program", "label": "进程与程序", "kind": "concept", "level": 2, "order": 0,
        "description": "程序是静态、被动、永久的；进程是动态、主动、临时的。",
        "terms": ["passive entity", "active entity", "program in execution"],
    },
    {
        "key": "state", "label": "进程的状态", "kind": "concept", "level": 2, "order": 1,
        "kp_name": "进程的状态",
        "description": "新建、就绪、运行、阻塞、终止，以及它们之间的合法转换。",
        "terms": ["Process State", "Diagram of Process State"],
    },
    {
        "key": "pcb", "label": "进程控制块", "kind": "concept", "level": 2, "order": 2,
        "kp_name": "进程控制块",
        "description": "PCB 用来保存进程标识、状态、调度信息、CPU 现场和内存管理信息。",
        "terms": ["Process Control Block (PCB)", "PCB"],
    },
    {
        "key": "memory", "label": "内存结构", "kind": "concept", "level": 2, "order": 3,
        "description": "代码段、数据段、堆、栈，以及操作系统维护的 PCB。",
        "terms": ["Process Structure in Memory", "Memory Layout of a C Program"],
    },
    {
        "key": "scheduling_core", "label": "进程调度", "kind": "concept", "level": 2, "order": 4,
        "kp_name": "进程调度",
        "description": "从就绪队列中选择进程并把 CPU 分配给它。",
        "terms": ["Process Scheduling", "scheduler"],
    },
    {
        "key": "switch", "label": "上下文切换", "kind": "concept", "level": 2, "order": 5,
        "kp_name": "上下文切换",
        "description": "保存旧进程现场、恢复新进程现场；切换时间属于系统开销。",
        "terms": ["Context Switch", "CPU Switch from Process to Process"],
    },
    {
        "key": "create", "label": "进程创建", "kind": "concept", "level": 2, "order": 6,
        "kp_name": "进程创建",
        "description": "父进程创建子进程，形成进程树，并决定资源共享方式。",
        "terms": ["Process Creation", "CreateProcess"],
    },
    {
        "key": "terminate", "label": "进程终止", "kind": "concept", "level": 2, "order": 7,
        "kp_name": "进程终止",
        "description": "正常退出、错误退出、致命错误或被其他进程终止。",
        "terms": ["Process Termination", "ExitProcess", "TerminateProcess"],
    },
    {
        "key": "ipc_core", "label": "进程间通信", "kind": "concept", "level": 2, "order": 8,
        "kp_name": "进程间通信",
        "description": "进程间交换信息和同步动作的机制。",
        "terms": ["Interprocess Communication", "IPC Communication Models"],
    },
    {
        "key": "pc_regs", "label": "程序计数器 / 寄存器", "kind": "detail", "level": 3, "order": 0,
        "description": "PCB 保存程序计数器和 CPU 寄存器内容，用于恢复运行现场。",
        "terms": ["Program counter", "CPU registers"],
    },
    {
        "key": "long", "label": "长期调度", "kind": "concept", "level": 3, "order": 1,
        "kp_name": "长期调度",
        "description": "作业调度：选择哪些作业进入内存，控制多道程序度，执行频率低。",
        "terms": ["Long-term scheduler", "Long-term scheduling"],
    },
    {
        "key": "short", "label": "短期调度", "kind": "concept", "level": 3, "order": 2,
        "kp_name": "短期调度",
        "description": "CPU 调度：从就绪队列选择进程并分配 CPU，执行频率高。",
        "terms": ["Short-term scheduler", "Short-term scheduling"],
    },
    {
        "key": "medium", "label": "中期调度", "kind": "concept", "level": 3, "order": 3,
        "kp_name": "中期调度",
        "description": "交换调度：在内存与外存之间换入换出进程，调节内存中的进程数量。",
        "terms": ["Medium-term Scheduler", "Medium-term scheduling"],
    },
    {
        "key": "queues", "label": "调度队列", "kind": "detail", "level": 3, "order": 4,
        "description": "作业队列、就绪队列和设备队列分别记录不同等待状态的进程。",
        "terms": ["Job queue", "Ready queue", "Device queues"],
    },
    {
        "key": "multiprog", "label": "多道程序度", "kind": "detail", "level": 3, "order": 5,
        "description": "同时驻留内存的进程数量，受长期调度与中期调度影响。",
        "terms": ["degree of multiprogramming"],
    },
    {
        "key": "parent_child", "label": "父子进程", "kind": "detail", "level": 3, "order": 6,
        "description": "父子进程可共享全部、部分或不共享资源，也可以并发或等待。",
        "terms": ["Parent process create children", "A tree of processes"],
    },
    {
        "key": "shm", "label": "共享内存", "kind": "detail", "level": 3, "order": 7,
        "description": "进程共享一块内存区域，需要自行处理同步；有界缓冲区是典型例子。",
        "terms": ["Shared memory", "Bounded-Buffer"],
    },
    {
        "key": "msg", "label": "消息传递", "kind": "detail", "level": 3, "order": 8,
        "description": "通过 send / receive 交换消息，不依赖共享变量。",
        "terms": ["Message passing", "Message system"],
    },
    {
        "key": "pipe", "label": "管道", "kind": "detail", "level": 3, "order": 9,
        "description": "把前一个进程的输出连接到后一个进程的输入，本质是内核缓冲区。",
        "terms": ["CreatePipe", "NamedPipe", "Pipe"],
    },
    {
        "key": "socket", "label": "套接字", "kind": "detail", "level": 3, "order": 10,
        "description": "客户机—服务器系统中的进程通信方式。",
        "terms": ["Sockets"],
    },
    {
        "key": "direct", "label": "直接通信", "kind": "detail", "level": 4, "order": 0,
        "description": "发送方和接收方显式指定对方进程。",
        "terms": ["Direct Communication"],
    },
    {
        "key": "indirect", "label": "间接通信", "kind": "detail", "level": 4, "order": 1,
        "description": "消息通过邮箱（mailbox / port）间接传递。",
        "terms": ["Indirect Communication"],
    },
    {
        "key": "blocking", "label": "阻塞 / 非阻塞", "kind": "detail", "level": 4, "order": 2,
        "description": "阻塞是同步、非阻塞是异步；发送和接收都可以是阻塞或非阻塞。",
        "terms": ["blocking or non-blocking", "Blocking send"],
    },
    {
        "key": "producer", "label": "生产者-消费者", "kind": "detail", "level": 4, "order": 3,
        "description": "合作进程的典型范式；共享有界缓冲区时需要处理同步与互斥。",
        "terms": ["Producer-Consumer"],
    },
]

OS_EDGES = [
    ("process", "basics", "包含"), ("process", "scheduling", "包含"),
    ("process", "lifecycle", "包含"), ("process", "ipc", "包含"),
    ("basics", "program", "辨析"), ("basics", "state", "描述"),
    ("basics", "pcb", "管理"), ("basics", "memory", "组成"),
    ("scheduling", "scheduling_core", "核心"), ("scheduling", "switch", "切换"),
    ("lifecycle", "create", "包括"), ("lifecycle", "terminate", "包括"),
    ("ipc", "ipc_core", "核心"),
    ("scheduling_core", "long", "分为"), ("scheduling_core", "short", "分为"),
    ("scheduling_core", "medium", "分为"), ("scheduling_core", "queues", "依赖"),
    ("scheduling_core", "multiprog", "影响"),
    ("pcb", "pc_regs", "保存"), ("switch", "pc_regs", "保存 / 恢复"),
    ("switch", "pcb", "操作"), ("long", "multiprog", "控制"),
    ("medium", "multiprog", "调节"), ("long", "queues", "读取"),
    ("short", "queues", "读取"), ("create", "parent_child", "形成"),
    ("ipc_core", "shm", "方式"), ("ipc_core", "msg", "方式"),
    ("ipc_core", "pipe", "方式"), ("ipc_core", "socket", "方式"),
    ("shm", "producer", "典型问题"), ("msg", "direct", "模式"),
    ("msg", "indirect", "模式"), ("msg", "blocking", "模式"),
]


def _os_graph(
    points: list[KnowledgePoint], clues: list[ReviewClue], page_texts: list[tuple[int, str]],
) -> KnowledgeGraphResponse:
    point_by_name = {point.name: point for point in points}
    gap_points = {clue.knowledge_point_id for clue in clues if clue.id.startswith("gap-")}
    recognition_points = {
        clue.knowledge_point_id for clue in clues if clue.id.startswith("recognition-")
    }
    id_by_key: dict[str, str] = {}
    nodes: list[KnowledgeGraphNode] = []
    for spec in OS_NODES:
        point = point_by_name.get(spec["kp_name"]) if "kp_name" in spec else None
        if "kp_name" in spec and point is None:
            continue
        node_id = point.id if point is not None else f"graph-os-{spec['key']}"
        id_by_key[spec["key"]] = node_id
        terms = [_normalize(term) for term in spec.get("terms", [])]
        pages = [
            page for page, text in page_texts
            if any(term in _normalize(text) for term in terms)
        ]
        clue_kind = (
            "gap" if point is not None and point.id in gap_points
            else "recognition" if point is not None and point.id in recognition_points
            else None
        )
        nodes.append(KnowledgeGraphNode(
            id=node_id, label=spec["label"], kind=spec["kind"],
            description=spec["description"], pages=pages,
            level=spec["level"], order=spec["order"],
            knowledge_point_id=point.id if point is not None else None,
            clue_kind=clue_kind,
        ))

    mapped_points = {spec.get("kp_name") for spec in OS_NODES if spec.get("kp_name")}
    extra_points = sorted(
        (item for item in points if item.name not in mapped_points),
        key=lambda item: item.name,
    )
    for order, point in enumerate(
        extra_points, start=20,
    ):
        node_id = point.id
        nodes.append(KnowledgeGraphNode(
            id=node_id, label=point.name, kind="concept",
            description="当前课次新增的知识点。", pages=[],
            level=2, order=order, knowledge_point_id=point.id,
            clue_kind="gap" if point.id in gap_points else None,
        ))
    edges = [
        KnowledgeGraphEdge(
            source=id_by_key[source], target=id_by_key[target], relation=relation,
        )
        for source, target, relation in OS_EDGES
        if source in id_by_key and target in id_by_key
    ]
    for point in extra_points:
        if "process" in id_by_key:
            edges.append(KnowledgeGraphEdge(
                source=id_by_key["process"], target=point.id, relation="相关",
            ))
    return KnowledgeGraphResponse(nodes=nodes, edges=edges)


def _generic_graph(
    course: Course, points: list[KnowledgePoint], page_texts: list[tuple[int, str]],
) -> KnowledgeGraphResponse:
    root_id = "graph-course-root"
    nodes = [KnowledgeGraphNode(
        id=root_id, label=course.name, kind="root",
        description="本课次的知识点概览。", pages=[], level=0, order=0,
    )]
    edges: list[KnowledgeGraphEdge] = []
    for order, point in enumerate(points):
        term = _normalize(point.name)
        pages = [page for page, text in page_texts if term and term in _normalize(text)]
        nodes.append(KnowledgeGraphNode(
            id=point.id, label=point.name, kind="concept",
            description="课程知识点，已在课堂材料中定位相关页面。",
            pages=pages, level=1, order=order, knowledge_point_id=point.id,
        ))
        edges.append(KnowledgeGraphEdge(source=root_id, target=point.id, relation="包含"))
    return KnowledgeGraphResponse(nodes=nodes, edges=edges)


def build_knowledge_graph(db: Session, session_id: str) -> KnowledgeGraphResponse:
    lesson = db.get(ClassSession, session_id)
    if lesson is None:
        return KnowledgeGraphResponse(nodes=[], edges=[], slide_count=0)
    course = db.get(Course, lesson.course_id)
    points = db.exec(
        select(KnowledgePoint).where(KnowledgePoint.course_id == lesson.course_id)
    ).all()
    clues = list(db.exec(
        select(ReviewClue).where(ReviewClue.session_id == session_id)
    ).all())
    slide_rows = db.exec(
        select(Slide, Material)
        .join(Material, Material.id == Slide.material_id)
        .where(Material.session_id == session_id)
        .order_by(Slide.page, Slide.id)
    ).all()
    page_texts = [(slide.page, slide.text or "") for slide, _ in slide_rows]
    source = next((material.filename for _, material in slide_rows), None)

    if course is not None and course.course_code == "CS-OS":
        graph = _os_graph(list(points), clues, page_texts)
    elif course is not None:
        graph = _generic_graph(course, list(points), page_texts)
    else:
        graph = KnowledgeGraphResponse(nodes=[], edges=[], slide_count=0)
    return KnowledgeGraphResponse(
        nodes=graph.nodes, edges=graph.edges,
        slide_count=len(slide_rows), source_name=source,
    )
