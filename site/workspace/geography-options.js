import { placeRoles } from "./labels.js";
import { activePlaceRole } from "./selection.js";
import { cubeYearFilter } from "./geography-model.js";

export function resolveGeographyOptions(work, result, requested) {
  const placeRole = activePlaceRole(work);
  const fixedRole = work.connection?.kind === "place" && work.scope === "shared" && result.parts.size > 1;
  const { useLegacyRole, ...viewOptions } = requested;
  const restrictByDefault = useLegacyRole || work.connection?.kind === "place" || placeRole !== "depicted";
  const allRoles = Object.keys(placeRoles);
  const roles = fixedRole
    ? (placeRole === "all" ? allRoles : [placeRole])
    : requested.roles ?? (!restrictByDefault || placeRole === "all" ? allRoles : [placeRole]);
  const includeProposed = fixedRole ? work.includeProposed
    : requested.includeProposed ?? (!restrictByDefault || work.includeProposed);
  const options = {
    ...viewOptions, ...cubeYearFilter(requested), roles, includeProposed,
    unknownPlaceProposals: !fixedRole && (requested.unknownPlaceProposals ?? !restrictByDefault),
  };
  return { options, fixedRole, pinnedRole: restrictByDefault ? placeRole : null };
}
