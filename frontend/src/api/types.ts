/* Generado desde backend/app/core con `make types`. No editar a mano. */

export type GridResolution = number;
export type TargetHeight = number;
export type VisibleThreshold = number;
/**
 * @minItems 2
 * @maxItems 2
 */
export type Origin = [number, number];
export type Resolution = number;
export type Cols = number;
export type Rows = number;
export type Values = (number | null)[][];
export type Exterior = [number, number][];
export type Holes = [number, number][][];
export type AreaM2 = number;
export type BlindZones = BlindZone[];
export type PersonId = string;
export type DeskId = string | null;
export type VisibleFraction = number;
export type OccludedBy = string[];
export type PerStudent = StudentVisibility[];
export type Id = string;
export type Kind = "person" | "object";
export type BlindAreaM2 = number;
export type OccludersRanking = Occluder[];
export type TotalAreaM2 = number;
export type UnsupervisedAreaM2 = number;
export type UnsupervisedFraction = number;
export type StudentsAtRisk = number;
export type ComputeMs = number;
export type Kind1 = "move_observer" | "add_observer" | "move_teacher_desk" | "raise_platform";
export type TargetId = string;
export type Description = string;
export type Name = string;
/**
 * ancho (pared de la pizarra), m
 */
export type Width = number;
/**
 * largo (frente → fondo), m
 */
export type Length = number;
export type Rows1 = number;
/**
 * columnas de mesas
 */
export type Columns = number;
export type SeatsPerDesk = 1 | 2;
export type DeskDepth = number;
/**
 * de una fila a la siguiente
 */
export type RowPitch = number;
/**
 * pizarra → primera fila
 */
export type FrontGap = number;
export type TeacherDesk = "left" | "right" | "center" | "none";
export type Door = "front_left" | "front_right" | "back_left" | "back_right" | "none";
export type FillStudents = boolean;
export type Id1 = string;
/**
 * @minItems 2
 * @maxItems 2
 */
export type Position = [number, number];
export type EyeHeight = number;
export type FacingDeg = number;
export type FovDeg = number;
export type MaxDistance = number;
export type TimeWeight = number;
export type Description1 = string;
export type Changes = Change[];
export type Version = "1.0";
export type Name1 = string;
export type Units = "m";
/**
 * @minItems 3
 * @maxItems 1000
 */
export type Boundary = [[number, number], [number, number], [number, number], ...[number, number][]];
export type Id2 = string;
export type Type =
  "student_desk" | "chair" | "teacher_desk" | "whiteboard" | "wall" | "column" | "door" | "window" | "shelf" | "other";
/**
 * @minItems 3
 */
export type Footprint = [[number, number], [number, number], [number, number], ...[number, number][]];
export type ZMin = number;
export type ZMax = number;
export type BlocksVision = boolean;
/**
 * @minItems 2
 * @maxItems 2
 */
export type Position1 = [number, number];
export type FacingDeg1 = number;
export type Confidence = number | null;
/**
 * @maxItems 5000
 */
export type Objects = RoomObject[];
export type Id3 = string;
export type Role = "student" | "teacher";
/**
 * @minItems 2
 * @maxItems 2
 */
export type Position2 = [number, number];
export type SeatId = string | null;
export type Posture = "seated" | "standing";
export type Radius = number;
export type Height = number;
/**
 * @maxItems 2000
 */
export type People = Person[];
/**
 * @maxItems 50
 */
export type Observers = Observer[];
export type DeltaUnsupervisedM2 = number;
export type DeltaUnsupervisedFraction = number;
export type DeltaStudentsAtRisk = number;
export type Explanation = string;
export type Variants = Variant[];
export type Evaluated = number;
export type ComputeMs1 = number;
export type Kind2 = "summary" | "observer" | "student_at_risk" | "occluder" | "walk_point" | "ok";
export type Message = string;
export type Severity = "info" | "warning" | "critical";
export type TargetIds = string[];
export type EstimatedGainM2 = number | null;

export interface AulaVisionContracts {}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "AnalysisConfig".
 */
export interface AnalysisConfig {
  grid_resolution?: GridResolution;
  target_height?: TargetHeight;
  visible_threshold?: VisibleThreshold;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "AnalysisResult".
 */
export interface AnalysisResult {
  visibility_grid: VisibilityGrid;
  blind_zones: BlindZones;
  per_student: PerStudent;
  occluders_ranking: OccludersRanking;
  summary: Summary;
}
/**
 * Grilla de visibilidad combinada [0..1]. values[row][col]; row 0 = y más baja.
 *
 * El centro de la celda (row, col) es origin + resolution * (col + 0.5, row + 0.5).
 * None = celda fuera del contorno del salón.
 *
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "VisibilityGrid".
 */
export interface VisibilityGrid {
  origin: Origin;
  resolution: Resolution;
  cols: Cols;
  rows: Rows;
  values: Values;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "BlindZone".
 */
export interface BlindZone {
  exterior: Exterior;
  holes?: Holes;
  area_m2: AreaM2;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "StudentVisibility".
 */
export interface StudentVisibility {
  person_id: PersonId;
  desk_id: DeskId;
  visible_fraction: VisibleFraction;
  occluded_by: OccludedBy;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Occluder".
 */
export interface Occluder {
  id: Id;
  kind: Kind;
  blind_area_m2: BlindAreaM2;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Summary".
 */
export interface Summary {
  total_area_m2: TotalAreaM2;
  unsupervised_area_m2: UnsupervisedAreaM2;
  unsupervised_fraction: UnsupervisedFraction;
  students_at_risk: StudentsAtRisk;
  compute_ms: ComputeMs;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Change".
 */
export interface Change {
  kind: Kind1;
  target_id: TargetId;
  description: Description;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "LayoutParams".
 */
export interface LayoutParams {
  name?: Name;
  width?: Width;
  length?: Length;
  rows?: Rows1;
  columns?: Columns;
  seats_per_desk?: SeatsPerDesk;
  desk_depth?: DeskDepth;
  row_pitch?: RowPitch;
  front_gap?: FrontGap;
  teacher_desk?: TeacherDesk;
  door?: Door;
  fill_students?: FillStudents;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Observer".
 */
export interface Observer {
  id: Id1;
  position: Position;
  eye_height?: EyeHeight;
  facing_deg?: FacingDeg;
  fov_deg?: FovDeg;
  max_distance?: MaxDistance;
  time_weight?: TimeWeight;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "OptimizeResult".
 */
export interface OptimizeResult {
  baseline: Summary;
  variants: Variants;
  evaluated: Evaluated;
  compute_ms: ComputeMs1;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Variant".
 */
export interface Variant {
  description: Description1;
  changes: Changes;
  room: Room25D;
  summary: Summary;
  delta_unsupervised_m2: DeltaUnsupervisedM2;
  delta_unsupervised_fraction: DeltaUnsupervisedFraction;
  delta_students_at_risk: DeltaStudentsAtRisk;
  explanation: Explanation;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Room25D".
 */
export interface Room25D {
  version?: Version;
  name: Name1;
  units?: Units;
  boundary: Boundary;
  objects?: Objects;
  people?: People;
  observers?: Observers;
  analysis_config?: AnalysisConfig1;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "RoomObject".
 */
export interface RoomObject {
  id: Id2;
  type: Type;
  footprint: Footprint;
  z_min?: ZMin;
  z_max: ZMax;
  blocks_vision?: BlocksVision;
  seat_slot?: SeatSlot | null;
  confidence?: Confidence;
}
/**
 * Dónde se sienta un alumno en una silla.
 *
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "SeatSlot".
 */
export interface SeatSlot {
  position: Position1;
  facing_deg?: FacingDeg1;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Person".
 */
export interface Person {
  id: Id3;
  role?: Role;
  position: Position2;
  seat_id?: SeatId;
  posture?: Posture;
  radius?: Radius;
  height?: Height;
}
export interface AnalysisConfig1 {
  grid_resolution?: GridResolution;
  target_height?: TargetHeight;
  visible_threshold?: VisibleThreshold;
}
/**
 * This interface was referenced by `AulaVisionContracts`'s JSON-Schema
 * via the `definition` "Recommendation".
 */
export interface Recommendation {
  kind: Kind2;
  message: Message;
  severity: Severity;
  target_ids?: TargetIds;
  estimated_gain_m2?: EstimatedGainM2;
}
