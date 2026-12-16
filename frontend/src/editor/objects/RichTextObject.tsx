import type Konva from "konva";
import { useMemo } from "react";
import { Group, Line as KLine, Rect, Text } from "react-konva";
import { layoutRich } from "../../lib/richLayout";
import { richLinesFor } from "../../lib/richLines";
import type { TextObject as TextObjectModel } from "../types";

type Props = {
  object: TextObjectModel;
  scale: number;
  draggable: boolean;
  emphasisForms: string[];
  onSelect: (e: Konva.KonvaEventObject<unknown>) => void;
  onChange: (patch: Partial<TextObjectModel>) => void;
  onDragStart?: (e: Konva.KonvaEventObject<DragEvent>) => void;
  onDragMoved?: (patch: { x: number; y: number }, e: Konva.KonvaEventObject<DragEvent>) => void;
};

const MEASURE_PX_PER_MM = 10;
let measureCtx: CanvasRenderingContext2D | null = null;

/** Width in mm of `text` at `sizeMm`, measured with the browser font. */
function measureMm(family: string) {
  return (text: string, bold: boolean, italic: boolean, sizeMm: number) => {
    measureCtx ??= document.createElement("canvas").getContext("2d");
    if (!measureCtx) return text.length * sizeMm * 0.55;
    const px = sizeMm * MEASURE_PX_PER_MM;
    measureCtx.font = `${italic ? "italic " : ""}${bold ? "bold " : ""}${px}px ${family}`;
    return measureCtx.measureText(text).width / MEASURE_PX_PER_MM;
  };
}

/**
 * Rich text on the canvas: a Konva Group of one Text node per styled
 * segment (+ a line per underlined segment). Plain objects keep using
 * TextObject; this one handles `rich` and `boldAllergens`.
 */
export function RichTextObject({
  object,
  scale,
  draggable,
  emphasisForms,
  onSelect,
  onChange,
  onDragStart,
  onDragMoved,
}: Props) {
  const hasWidth = typeof object.width === "number" && object.width > 0;
  const hasHeight = typeof object.height === "number" && object.height > 0;
  const isBlock = hasWidth && hasHeight;

  const layout = useMemo(
    () =>
      layoutRich(richLinesFor(object, emphasisForms), {
        fontSize: object.fontSize,
        width: hasWidth ? object.width : undefined,
        align: object.align ?? "left",
        measure: measureMm(object.fontFamily),
      }),
    [object, emphasisForms, hasWidth],
  );

  const boxW = hasWidth ? object.width! : Math.max(1, ...layout.lines.map((l) => l.width));
  const boxH = isBlock
    ? object.height!
    : Math.max(
        object.fontSize,
        layout.lines.reduce((a, l) => a + l.height, 0),
      );

  return (
    <Group
      id={object.id}
      x={object.x * scale}
      y={object.y * scale}
      rotation={object.rotation ?? 0}
      opacity={object.printable === false ? 0.5 : 1}
      draggable={draggable}
      onMouseDown={onSelect}
      onTap={onSelect}
      onDragStart={onDragStart}
      onDragEnd={(e) => {
        const patch = { x: e.target.x() / scale, y: e.target.y() / scale };
        if (onDragMoved) onDragMoved(patch, e);
        else onChange(patch);
      }}
      onTransformEnd={(e) => {
        const node = e.target as Konva.Group;
        const sx = Math.abs(node.scaleX());
        const sy = Math.abs(node.scaleY());
        node.scaleX(1);
        node.scaleY(1);
        const patch: Partial<TextObjectModel> = {
          x: node.x() / scale,
          y: node.y() / scale,
          rotation: node.rotation(),
        };
        if (isBlock) {
          patch.width = Math.max(1, object.width! * sx);
          patch.height = Math.max(1, object.height! * sy);
        } else {
          patch.fontSize = Math.max(0.5, object.fontSize * ((sx + sy) / 2));
          if (hasWidth) patch.width = Math.max(1, object.width! * sx);
        }
        onChange(patch);
      }}
    >
      {/* Hit area so empty parts of the block select it and the transformer
          box matches the block, like the plain Konva Text. */}
      <Rect width={boxW * scale} height={boxH * scale} fill="rgba(0,0,0,0)" />
      {layout.lines.flatMap((line, li) =>
        line.segments.flatMap((seg, si) => {
          const fontStyle =
            seg.bold && seg.italic
              ? "italic bold"
              : seg.bold
                ? "bold"
                : seg.italic
                  ? "italic"
                  : "normal";
          const nodes = [
            <Text
              key={`t${li}-${si}`}
              x={seg.x * scale}
              y={line.top * scale}
              text={seg.text}
              fontSize={line.size * scale}
              fontFamily={object.fontFamily}
              fontStyle={fontStyle}
              fill={object.fill}
              listening={false}
            />,
          ];
          if (seg.underline) {
            const y = (line.top + line.size * 0.718 + line.size * 0.12) * scale;
            nodes.push(
              <KLine
                key={`u${li}-${si}`}
                points={[seg.x * scale, y, (seg.x + seg.width) * scale, y]}
                stroke={object.fill}
                strokeWidth={Math.max(1, line.size * 0.06 * scale)}
                listening={false}
              />,
            );
          }
          return nodes;
        }),
      )}
    </Group>
  );
}
