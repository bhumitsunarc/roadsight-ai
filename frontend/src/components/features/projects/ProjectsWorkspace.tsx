"use client";

import * as React from "react";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertTriangle,
  Camera,
  FolderKanban,
  MapPin,
  Route,
  Search,
} from "lucide-react";
import { DemoDataBanner } from "@/components/shared/DemoDataBanner";
import { PageHeader } from "@/components/shared/PageHeader";
import { StatCard } from "@/components/shared/StatCard";
import { EmptyState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { DEMO_PROJECTS, type DemoProjectCorridor } from "@/lib/demo-data";
import { formatNumber } from "@/lib/utils";
import { useAppSelector } from "@/store";

type RoadItem = DemoProjectCorridor["roads"][number];

export function ProjectsWorkspace() {
  const shouldReduceMotion = useReducedMotion();
  const unitSystem = useAppSelector((state) => state.workspace.unitSystem);

  const [search, setSearch] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState("all");
  const [surfaceFilter, setSurfaceFilter] = React.useState("all");
  const [selectedCorridor, setSelectedCorridor] = React.useState<{
    project: DemoProjectCorridor;
    road: RoadItem;
  } | null>(null);

  const filteredProjects = React.useMemo(() => {
    const q = search.trim().toLowerCase();
    return DEMO_PROJECTS.map((project) => {
      if (statusFilter !== "all" && project.status !== statusFilter) {
        return null;
      }
      const matchingRoads = project.roads.filter((road) => {
        if (surfaceFilter !== "all" && road.surfaceType !== surfaceFilter) {
          return false;
        }
        if (
          q &&
          !project.name.toLowerCase().includes(q) &&
          !project.code.toLowerCase().includes(q) &&
          !road.name.toLowerCase().includes(q) &&
          !road.roadCode.toLowerCase().includes(q)
        ) {
          return false;
        }
        return true;
      });
      if (matchingRoads.length === 0) return null;
      return { ...project, roads: matchingRoads };
    }).filter((p): p is DemoProjectCorridor => p !== null);
  }, [search, statusFilter, surfaceFilter]);

  const allMatchingRoads = filteredProjects.flatMap((p) => p.roads);
  const totalKm = allMatchingRoads.reduce((sum, r) => sum + r.lengthKm, 0);
  const totalInspections = allMatchingRoads.reduce(
    (sum, r) => sum + r.inspectionCount,
    0
  );
  const totalOpenPotholes = allMatchingRoads.reduce(
    (sum, r) => sum + r.openPotholes,
    0
  );

  const isImperial = unitSystem === "imperial";
  const distDisplay = (km: number) =>
    isImperial
      ? `${(km * 0.621371).toFixed(1)} mi`
      : `${km.toFixed(1)} km`;

  const resetFilters = () => {
    setSearch("");
    setStatusFilter("all");
    setSurfaceFilter("all");
  };

  const motionProps = shouldReduceMotion
    ? { initial: false, animate: { opacity: 1 } }
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.2, ease: "easeOut" as const },
      };

  return (
    <motion.div {...motionProps} className="space-y-6">
      <PageHeader
        title="Projects & Road Corridors"
        description="Municipal rehabilitation programs, arterial road corridor metadata, lane geometry, and linked inspection rollups."
        badge={<StatusBadge status="demo" label="Demo / Sample Data" />}
      />

      <DemoDataBanner
        title="Demo / Sample Data — Project & Road Registry"
        description="These infrastructure corridors illustrate the 13-table PostgreSQL schema (Projects -> Roads -> Inspections). Dedicated Project/Road CRUD endpoints are scheduled for Phase 2."
        actionHref="/inspections"
        actionLabel="Create Field Inspection"
      />

      {/* Summary KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Active Sample Projects"
          value={filteredProjects.length}
          icon={FolderKanban}
          footer="Municipal & Freight Districts"
        />
        <StatCard
          label="Managed Road Corridors"
          value={allMatchingRoads.length}
          icon={Route}
          footer={distDisplay(totalKm) + " total corridor length"}
        />
        <StatCard
          label="Linked Sample Inspections"
          value={formatNumber(totalInspections, 0)}
          icon={Camera}
          footer="Historical corridor passes"
        />
        <StatCard
          label="Sample Open Potholes"
          value={formatNumber(totalOpenPotholes, 0)}
          icon={AlertTriangle}
          footer="Pending crew dispatch"
        />
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 size-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              aria-label="Search projects or road corridors"
              placeholder="Search project code, corridor name, road code..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>

          <div className="md:col-span-3">
            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger aria-label="Filter by project status">
                <SelectValue placeholder="All Statuses" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Project Statuses</SelectItem>
                <SelectItem value="active">Active</SelectItem>
                <SelectItem value="planning">Planning</SelectItem>
                <SelectItem value="completed">Completed</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="md:col-span-3">
            <Select value={surfaceFilter} onValueChange={setSurfaceFilter}>
              <SelectTrigger aria-label="Filter by pavement surface">
                <SelectValue placeholder="All Surfaces" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Surface Types</SelectItem>
                <SelectItem value="asphalt">Asphalt</SelectItem>
                <SelectItem value="concrete">Concrete</SelectItem>
                <SelectItem value="composite">Composite</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="md:col-span-1">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="w-full"
              onClick={resetFilters}
            >
              Reset
            </Button>
          </div>
        </div>
      </Card>

      {/* Projects & Corridors List */}
      {filteredProjects.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No projects or corridors match filters"
          description="Clear search or surface filters to inspect the sample municipal road network."
          actionLabel="Reset Filters"
          onAction={resetFilters}
        />
      ) : (
        <div className="space-y-4">
          {filteredProjects.map((project) => (
            <Card key={project.id}>
              <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs font-semibold text-primary">
                      {project.code}
                    </code>
                    <CardTitle>{project.name}</CardTitle>
                    <StatusBadge status={project.status} />
                  </div>
                  <CardDescription className="mt-1">
                    {project.region} · {project.jurisdiction}
                  </CardDescription>
                </div>
              </CardHeader>

              <CardContent>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Road Code</TableHead>
                      <TableHead>Corridor Name</TableHead>
                      <TableHead>Surface</TableHead>
                      <TableHead className="text-right">Length</TableHead>
                      <TableHead className="text-right">Lanes</TableHead>
                      <TableHead className="text-right">Inspections</TableHead>
                      <TableHead className="text-right">Open Potholes</TableHead>
                      <TableHead className="text-right">Details</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {project.roads.map((road) => (
                      <TableRow key={road.id}>
                        <TableCell className="font-mono text-xs font-semibold whitespace-nowrap">
                          {road.roadCode}
                        </TableCell>
                        <TableCell className="font-medium text-foreground">
                          {road.name}
                        </TableCell>
                        <TableCell className="capitalize text-muted-foreground">
                          {road.surfaceType}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums whitespace-nowrap">
                          {distDisplay(road.lengthKm)}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {road.lanes}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {road.inspectionCount}
                        </TableCell>
                        <TableCell className="text-right font-mono font-semibold tabular-nums">
                          {road.openPotholes}
                        </TableCell>
                        <TableCell className="text-right">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setSelectedCorridor({ project, road })}
                          >
                            Inspect Corridor
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Corridor Detail Modal */}
      <Dialog
        open={Boolean(selectedCorridor)}
        onOpenChange={(open) => {
          if (!open) setSelectedCorridor(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {selectedCorridor?.road.name || "Corridor Details"}
            </DialogTitle>
            <DialogDescription>
              {selectedCorridor?.project.name} ({selectedCorridor?.project.code})
            </DialogDescription>
          </DialogHeader>

          {selectedCorridor && (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-md border border-border p-2.5">
                  <span className="block text-[11px] text-muted-foreground">
                    Road Code
                  </span>
                  <span className="font-mono font-semibold text-foreground">
                    {selectedCorridor.road.roadCode}
                  </span>
                </div>
                <div className="rounded-md border border-border p-2.5">
                  <span className="block text-[11px] text-muted-foreground">
                    Pavement Surface
                  </span>
                  <span className="capitalize font-medium text-foreground">
                    {selectedCorridor.road.surfaceType}
                  </span>
                </div>
                <div className="rounded-md border border-border p-2.5">
                  <span className="block text-[11px] text-muted-foreground">
                    Corridor Length &amp; Lanes
                  </span>
                  <span className="font-mono tabular-nums text-foreground">
                    {distDisplay(selectedCorridor.road.lengthKm)} ·{" "}
                    {selectedCorridor.road.lanes} lanes
                  </span>
                </div>
                <div className="rounded-md border border-border p-2.5">
                  <span className="block text-[11px] text-muted-foreground">
                    Sample Activity
                  </span>
                  <span className="font-mono tabular-nums text-foreground">
                    {selectedCorridor.road.inspectionCount} inspections ·{" "}
                    {selectedCorridor.road.openPotholes} open potholes
                  </span>
                </div>
              </div>

              <DialogFooter className="pt-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href="/road-map">
                    <MapPin className="size-3.5" aria-hidden="true" />
                    <span>View on Road Map</span>
                  </Link>
                </Button>
                <Button variant="primary" size="sm" asChild>
                  <Link href="/inspections">
                    <Camera className="size-3.5" aria-hidden="true" />
                    <span>Log Inspection</span>
                  </Link>
                </Button>
              </DialogFooter>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </motion.div>
  );
}
