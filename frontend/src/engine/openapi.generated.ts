// Generated from FastAPI by scripts/api-types.

export interface paths {
    "/api/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["health_api_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/catalog": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Catalog */
        get: operations["get_catalog_api_catalog_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exhibits/{exhibit_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Exhibit Detail */
        get: operations["exhibit_detail_api_exhibits__exhibit_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exhibits/{exhibit_id}/knowledge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Exhibit Knowledge */
        get: operations["exhibit_knowledge_api_exhibits__exhibit_id__knowledge_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/previews": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Previews */
        get: operations["get_previews_api_previews_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exhibits/{exhibit_id}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start Run */
        post: operations["start_run_api_exhibits__exhibit_id__runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exhibits/{exhibit_id}/compare": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Compare */
        post: operations["compare_api_exhibits__exhibit_id__compare_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Run Status */
        get: operations["run_status_api_runs__run_id__get"];
        put?: never;
        post?: never;
        /** Cancel Run */
        delete: operations["cancel_run_api_runs__run_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** Bars */
        Bars: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "bars";
            /** Values */
            values: (number)[];
            /** Labels */
            labels?: string[];
            /** Active */
            active?: number[];
            /** Done */
            done?: number[];
        } & {
            [key: string]: unknown;
        };
        /** CatalogResponse */
        CatalogResponse: {
            /** Galleries */
            galleries: components["schemas"]["GallerySummary"][];
            /** Exhibits */
            exhibits: components["schemas"]["ExhibitSummary"][];
        };
        /** CodeReference */
        CodeReference: {
            /** File */
            file: string;
            /** Line */
            line: number;
        };
        /** CompareRequest */
        CompareRequest: {
            /** Variants */
            variants: {
                [key: string]: unknown;
            }[];
            /**
             * Seed
             * @default 42
             */
            seed?: number;
        };
        /** ComparisonResponse */
        ComparisonResponse: {
            /** Runs */
            runs: components["schemas"]["RunResponse"][];
        };
        /** Contour */
        Contour: {
            /** Path */
            path: [
                number,
                number
            ][];
        } & {
            [key: string]: unknown;
        };
        /** ErrorDetail */
        ErrorDetail: {
            /** Code */
            code: string;
            /** Message */
            message: string;
        };
        /** ErrorResponse */
        ErrorResponse: {
            error: components["schemas"]["ErrorDetail"];
        };
        /** ExhibitDetail */
        ExhibitDetail: {
            /** Id */
            id: string;
            /** Gallery */
            gallery: string;
            /** Title */
            title: string;
            /** English */
            english: string;
            /** Description */
            description: string;
            /** Difficulty */
            difficulty: string;
            /** Tags */
            tags: string[];
            /** Preview */
            preview: string;
            /** Params */
            params: components["schemas"]["ParameterSchema"][];
            /** Presets */
            presets: {
                [key: string]: {
                    [key: string]: string | number | boolean;
                };
            };
            /** Compare Key */
            compare_key: string | null;
        };
        /** ExhibitSummary */
        ExhibitSummary: {
            /** Id */
            id: string;
            /** Gallery */
            gallery: string;
            /** Title */
            title: string;
            /** English */
            english: string;
            /** Description */
            description: string;
            /** Difficulty */
            difficulty: string;
            /** Tags */
            tags: string[];
            /** Preview */
            preview: string;
        };
        /** Flow */
        Flow: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "flow";
            /** Items */
            items: components["schemas"]["FlowItem"][];
        } & {
            [key: string]: unknown;
        };
        /** FlowItem */
        FlowItem: {
            /** Label */
            label: string;
            /** Detail */
            detail?: string | null;
            /** Active */
            active?: boolean;
        } & {
            [key: string]: unknown;
        };
        /** GallerySummary */
        GallerySummary: {
            /** Id */
            id: string;
            /** Title */
            title: string;
            /** English */
            english: string;
            /** Accent */
            accent: string;
            /** Icon */
            icon: string;
            /** Description */
            description: string;
            /** Roadmap */
            roadmap: string[];
        };
        /** Grid */
        Grid: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "grid";
            /** Cells */
            cells: string[][];
            /** Weights */
            weights?: (number | null)[][];
        } & {
            [key: string]: unknown;
        };
        /** Health */
        Health: {
            /**
             * Status
             * @constant
             */
            status: "ok";
            /** Schema Version */
            schema_version: string;
            /** Exhibit Count */
            exhibit_count: number;
        };
        /** JobResponse */
        JobResponse: {
            /** Run Id */
            run_id: string;
            /** Algorithm Id */
            algorithm_id: string;
            status: components["schemas"]["JobStatus"];
            /** Result */
            result: components["schemas"]["RunResponse"] | components["schemas"]["ComparisonResponse"] | null;
            error: components["schemas"]["ErrorDetail"] | null;
        };
        /**
         * JobStatus
         * @enum {string}
         */
        JobStatus: "queued" | "running" | "completed" | "failed" | "cancelled";
        /** KnowledgeResponse */
        KnowledgeResponse: {
            /** Markdown */
            markdown: string;
            source: components["schemas"]["SourceFile"];
        };
        /** Line */
        Line: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "line";
            /** Series */
            series: components["schemas"]["Series"][];
            /** Xlabel */
            xLabel?: string;
            /** Ylabel */
            yLabel?: string;
            /** Contours */
            contours?: components["schemas"]["Contour"][];
        } & {
            [key: string]: unknown;
        };
        /** Matrix */
        Matrix: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "matrix";
            /** Values */
            values: (number | string | boolean | null)[][];
            /** Rows */
            rows?: string[];
            /** Columns */
            columns?: string[];
            /** Active */
            active?: [
                number,
                number
            ][];
            /** Selectable */
            selectable?: boolean;
            /**
             * Scale
             * @enum {string}
             */
            scale?: "probability" | "diverging";
        } & {
            [key: string]: unknown;
        };
        /** ParameterSchema */
        ParameterSchema: {
            /** Key */
            key: string;
            /** Label */
            label: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "text" | "textarea" | "grid" | "points" | "image" | "number" | "integer" | "boolean" | "select";
            /** Default */
            default: string | number | boolean;
            /** Help */
            help: string;
            /** Min */
            min: number | null;
            /** Max */
            max: number | null;
            /** Step */
            step: number | null;
            /** Options */
            options: {
                [key: string]: string;
            };
        };
        /** RunRequest */
        RunRequest: {
            /** Params */
            params?: {
                [key: string]: unknown;
            };
            /**
             * Seed
             * @default 42
             */
            seed?: number;
        };
        /** RunResponse */
        RunResponse: {
            /** Schema Version */
            schema_version: string;
            /** Algorithm Id */
            algorithm_id: string;
            /** Run Id */
            run_id: string;
            /** Seed */
            seed: number;
            /** Params */
            params: {
                [key: string]: string | number | boolean;
            };
            /** Events */
            events: components["schemas"]["TraceEvent"][];
            result: components["schemas"]["RunResult"];
            /** Elapsed Ms */
            elapsed_ms: number;
        };
        /** RunResult */
        RunResult: {
            /** Metrics */
            metrics?: {
                [key: string]: string | number | boolean | null;
            };
        } & {
            [key: string]: unknown;
        };
        /** Scatter */
        Scatter: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "scatter";
            /** Points */
            points: components["schemas"]["ScatterPoint"][];
            /** Lines */
            lines?: components["schemas"]["Series"][];
            /** Regions */
            regions?: components["schemas"]["ScatterRegion"][];
            /** Domain */
            domain?: [
                number,
                number,
                number,
                number
            ];
            /** Equalaspect */
            equalAspect?: boolean;
        } & {
            [key: string]: unknown;
        };
        /** ScatterPoint */
        ScatterPoint: {
            /** X */
            x: number;
            /** Y */
            y: number;
            /** Group */
            group?: number;
            /** Label */
            label?: string;
            /** Shape */
            shape?: string;
        } & {
            [key: string]: unknown;
        };
        /** ScatterRegion */
        ScatterRegion: {
            /** X */
            x: number;
            /** Y */
            y: number;
            /** Width */
            width: number;
            /** Height */
            height: number;
            /** Group */
            group: number;
        } & {
            [key: string]: unknown;
        };
        /** Series */
        Series: {
            /** Name */
            name: string;
            /** Points */
            points: [
                number,
                number
            ][];
        } & {
            [key: string]: unknown;
        };
        /** SourceFile */
        SourceFile: {
            /** File */
            file: string;
            /** Text */
            text: string;
        };
        /** Table */
        Table: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "table";
            /** Columns */
            columns: string[];
            /** Rows */
            rows: (number | string | boolean | null)[][];
            /** Active */
            active?: number;
        } & {
            [key: string]: unknown;
        };
        /** TextVisual */
        TextVisual: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "text";
            /** Text */
            text: string;
        } & {
            [key: string]: unknown;
        };
        /** Token */
        Token: {
            /** Text */
            text: string;
            /** Id */
            id?: number | string;
            /** Active */
            active?: boolean;
        } & {
            [key: string]: unknown;
        };
        /** Tokens */
        Tokens: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "tokens";
            /** Items */
            items: components["schemas"]["Token"][];
        } & {
            [key: string]: unknown;
        };
        /** TraceEvent */
        TraceEvent: {
            /** Step */
            step: number;
            /** Phase */
            phase: string;
            /** Event Type */
            event_type: string;
            state: components["schemas"]["TraceState"];
            /** Metrics */
            metrics: {
                [key: string]: string | number | boolean | null;
            };
            /** Explanation */
            explanation: string;
            code_reference: components["schemas"]["CodeReference"];
        };
        /** TraceState */
        TraceState: {
            /** Views */
            views?: (components["schemas"]["Bars"] | components["schemas"]["Matrix"] | components["schemas"]["Line"] | components["schemas"]["Scatter"] | components["schemas"]["Grid"] | components["schemas"]["Tree"] | components["schemas"]["Tokens"] | components["schemas"]["Table"] | components["schemas"]["Flow"] | components["schemas"]["TextVisual"])[];
        } & {
            [key: string]: unknown;
        };
        /** Tree */
        Tree: {
            /** Title */
            title: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            kind: "tree";
            /** Nodes */
            nodes: components["schemas"]["TreeNode"][];
            /** Edges */
            edges: components["schemas"]["TreeEdge"][];
        } & {
            [key: string]: unknown;
        };
        /** TreeEdge */
        TreeEdge: {
            /** From */
            from: string;
            /** To */
            to: string;
            /** Label */
            label?: string;
        } & {
            [key: string]: unknown;
        };
        /** TreeNode */
        TreeNode: {
            /** Id */
            id: string;
            /** Label */
            label: string;
            /** Detail */
            detail?: string;
            /** Active */
            active?: boolean;
            /** Level */
            level?: number;
        } & {
            [key: string]: unknown;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    health_api_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
        };
    };
    get_catalog_api_catalog_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CatalogResponse"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
        };
    };
    exhibit_detail_api_exhibits__exhibit_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                exhibit_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExhibitDetail"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    exhibit_knowledge_api_exhibits__exhibit_id__knowledge_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                exhibit_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["KnowledgeResponse"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_previews_api_previews_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: (components["schemas"]["Bars"] | components["schemas"]["Matrix"] | components["schemas"]["Line"] | components["schemas"]["Scatter"] | components["schemas"]["Grid"] | components["schemas"]["Tree"] | components["schemas"]["Tokens"] | components["schemas"]["Table"] | components["schemas"]["Flow"] | components["schemas"]["TextVisual"])[];
                    };
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
        };
    };
    start_run_api_exhibits__exhibit_id__runs_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                exhibit_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RunRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobResponse"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_api_exhibits__exhibit_id__compare_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                exhibit_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CompareRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobResponse"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Request Entity Too Large */
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    run_status_api_runs__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobResponse"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    cancel_run_api_runs__run_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobResponse"];
                };
            };
            /** @description Invalid Host header */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description Forbidden */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Entity */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
}

export const experimentSeed = {"min":0,"max":4294967295,"default":42} as const;
export const comparisonGroups = {"min":2,"max":3} as const;
