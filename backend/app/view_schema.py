"""Wire format for the shared browser canvas and exhibit previews."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import ConfigDict, Field, with_config


Number = int | float
Pair = tuple[Number, Number]
Cells = list[list[Number | str | bool | None]]


@with_config(ConfigDict(extra="allow"))
class Chart(TypedDict):
    title: str


class Bars(Chart):
    kind: Literal["bars"]
    values: list[Number]
    labels: NotRequired[list[str]]
    active: NotRequired[list[int]]
    done: NotRequired[list[int]]


class Matrix(Chart):
    kind: Literal["matrix"]
    values: Cells
    rows: NotRequired[list[str]]
    columns: NotRequired[list[str]]
    active: NotRequired[list[tuple[int, int]]]
    selectable: NotRequired[bool]
    scale: NotRequired[Literal["probability", "diverging"]]


class Series(TypedDict):
    name: str
    points: list[Pair]


class Contour(TypedDict):
    path: list[Pair]


class Line(Chart):
    kind: Literal["line"]
    series: list[Series]
    xLabel: NotRequired[str]
    yLabel: NotRequired[str]
    contours: NotRequired[list[Contour]]


class ScatterPoint(TypedDict):
    x: Number
    y: Number
    group: NotRequired[int]
    label: NotRequired[str]
    shape: NotRequired[str]


class ScatterRegion(TypedDict):
    x: Number
    y: Number
    width: Number
    height: Number
    group: int


class Scatter(Chart):
    kind: Literal["scatter"]
    points: list[ScatterPoint]
    lines: NotRequired[list[Series]]
    regions: NotRequired[list[ScatterRegion]]
    domain: NotRequired[tuple[Number, Number, Number, Number]]
    equalAspect: NotRequired[bool]


class Grid(Chart):
    kind: Literal["grid"]
    cells: list[list[str]]
    weights: NotRequired[list[list[Number | None]]]


class TreeNode(TypedDict):
    id: str
    label: str
    detail: NotRequired[str]
    active: NotRequired[bool]
    level: NotRequired[int]


TreeEdge = TypedDict("TreeEdge", {"from": str, "to": str, "label": NotRequired[str]})


class Tree(Chart):
    kind: Literal["tree"]
    nodes: list[TreeNode]
    edges: list[TreeEdge]


class Token(TypedDict):
    text: str
    id: NotRequired[int | str]
    active: NotRequired[bool]


class Tokens(Chart):
    kind: Literal["tokens"]
    items: list[Token]


class Table(Chart):
    kind: Literal["table"]
    columns: list[str]
    rows: Cells
    active: NotRequired[int]


class FlowItem(TypedDict):
    label: str
    detail: NotRequired[str | None]
    active: NotRequired[bool]


class Flow(Chart):
    kind: Literal["flow"]
    items: list[FlowItem]


class TextVisual(Chart):
    kind: Literal["text"]
    text: str


View = Annotated[Bars | Matrix | Line | Scatter | Grid | Tree | Tokens | Table | Flow | TextVisual, Field(discriminator="kind")]


@with_config(ConfigDict(extra="allow"))
class TraceState(TypedDict):
    views: NotRequired[list[View]]
