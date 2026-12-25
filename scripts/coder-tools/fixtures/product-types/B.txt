import { createLogger } from "../../../shared/logger"
import type { VendorRequest } from "../types"
const log = createLogger("api/vendor/product-types")
import { MedusaRequest, MedusaResponse } from "@medusajs/framework/http"
import { Modules } from "@medusajs/framework/utils"

/**
 * GET /vendor/product-types
 *
 * Lists all product types available in the system.
 * Product types are global and not vendor-specific, so all authenticated
 * vendors can view the full list to categorize their products.
 */
export async function GET(req: MedusaRequest, res: MedusaResponse) {
  const sellerId = (req as VendorRequest).auth_context?.actor_id

  if (!sellerId) {
    return res.status(401).json({ message: "Unauthorized" })
  }

  try {
    const productModuleService = req.scope.resolve(Modules.PRODUCT)

    // Extract query parameters for filtering and pagination
    const {
      q,
      id,
      value,
      limit = 20,
      offset = 0,
      order,
      _fields,
      ..._rest
    } = req.query as Record<string, unknown>

    // Build filters
    const filters: Record<string, unknown> = {}

    if (id) {
      filters.id = Array.isArray(id) ? id : [id]
    }

    if (value) {
      filters.value = Array.isArray(value) ? value : [value]
    }

    if (q) {
      filters.q = q
    }

    const requestedOrder = typeof order === "string" ? order : ""
    const descendingOrder = requestedOrder.startsWith("-")
    const orderKey = descendingOrder ? requestedOrder.slice(1) : requestedOrder
    const orderDirection = descendingOrder ? "DESC" : "ASC"
    const sortOrder: Record<string, "ASC" | "DESC"> = ["value", "created_at", "updated_at"].includes(orderKey)
      ? { [orderKey]: orderDirection }
      : { value: "ASC" }

    // List product types with pagination
    const [productTypes, count] = await productModuleService.listAndCountProductTypes(
      filters,
      {
        skip: parseInt(offset as string, 10) || 0,
        take: parseInt(limit as string, 10) || 20,
        order: sortOrder,
      }
    )

    res.json({
      product_types: productTypes,
      count,
      offset: parseInt(offset as string, 10) || 0,
      limit: parseInt(limit as string, 10) || 20,
    })
  } catch (error) {
    log.error("[VENDOR] Failed to fetch product types:", error)
    res.status(500).json({
      message: "Failed to fetch product types",
      error: error.message,
    })
  }
}
