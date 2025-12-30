"use client";

import { useState } from "react";
import { useSession } from "next-auth/react";
import { redirect } from "next/navigation";
import { ApiKeyManager } from "@/components/developer/ApiKeyManager";
import {
  Key,
  Book,
  Code,
  Terminal,
  ExternalLink,
  Copy,
  Check,
} from "lucide-react";
import { Button } from "@/components/ui/button";

type Tab = "keys" | "quickstart" | "sdks";

export default function DeveloperPage() {
  const { data: session, status } = useSession();
  const [activeTab, setActiveTab] = useState<Tab>("keys");
  const [copiedCode, setCopiedCode] = useState<string | null>(null);

  if (status === "loading") {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600" />
      </div>
    );
  }

  if (!session) {
    redirect("/login");
  }

  const copyToClipboard = async (code: string, id: string) => {
    await navigator.clipboard.writeText(code);
    setCopiedCode(id);
    setTimeout(() => setCopiedCode(null), 2000);
  };

  const tabs = [
    { id: "keys" as Tab, label: "API Keys", icon: Key },
    { id: "quickstart" as Tab, label: "Quick Start", icon: Terminal },
    { id: "sdks" as Tab, label: "SDKs", icon: Code },
  ];

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-4 py-6">
          <div className="flex items-center space-x-3">
            <div className="p-2 bg-blue-100 rounded-lg">
              <Code className="h-6 w-6 text-blue-600" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">
                Developer Portal
              </h1>
              <p className="text-gray-500">
                Integrate GeoNL into your applications
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-4">
          <nav className="flex space-x-8">
            {tabs.map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center space-x-2 py-4 border-b-2 font-medium text-sm transition-colors ${
                  activeTab === tab.id
                    ? "border-blue-600 text-blue-600"
                    : "border-transparent text-gray-500 hover:text-gray-700"
                }`}
              >
                <tab.icon className="h-4 w-4" />
                <span>{tab.label}</span>
              </button>
            ))}
          </nav>
        </div>
      </div>

      {/* Content */}
      <div className="max-w-6xl mx-auto px-4 py-8">
        {activeTab === "keys" && <ApiKeyManager />}

        {activeTab === "quickstart" && (
          <div className="space-y-8">
            <div>
              <h2 className="text-xl font-semibold text-gray-900 mb-2">
                Quick Start Guide
              </h2>
              <p className="text-gray-600">
                Get started with the GeoNL API in minutes
              </p>
            </div>

            {/* Step 1: Get API Key */}
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="flex items-center space-x-3 mb-4">
                <span className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 text-blue-600 font-semibold text-sm">
                  1
                </span>
                <h3 className="text-lg font-medium text-gray-900">
                  Create an API Key
                </h3>
              </div>
              <p className="text-gray-600 mb-4">
                Go to the API Keys tab and create a new key. Make sure to copy
                it - you won&apos;t be able to see it again.
              </p>
              <Button variant="outline" onClick={() => setActiveTab("keys")}>
                <Key className="h-4 w-4 mr-2" />
                Go to API Keys
              </Button>
            </div>

            {/* Step 2: Make your first request */}
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="flex items-center space-x-3 mb-4">
                <span className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 text-blue-600 font-semibold text-sm">
                  2
                </span>
                <h3 className="text-lg font-medium text-gray-900">
                  Make Your First Request
                </h3>
              </div>
              <p className="text-gray-600 mb-4">
                Use curl or your favorite HTTP client to make a query:
              </p>
              <CodeBlock
                id="curl-example"
                language="bash"
                code={`curl -X POST https://api.geonl.io/api/v1/query \\
  -H "X-API-Key: geonl_your_api_key" \\
  -H "Content-Type: application/json" \\
  -d '{"query": "Find all restaurants within 1km of Central Park"}'`}
                onCopy={copyToClipboard}
                copied={copiedCode === "curl-example"}
              />
            </div>

            {/* Step 3: Parse the response */}
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="flex items-center space-x-3 mb-4">
                <span className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 text-blue-600 font-semibold text-sm">
                  3
                </span>
                <h3 className="text-lg font-medium text-gray-900">
                  Parse the Response
                </h3>
              </div>
              <p className="text-gray-600 mb-4">
                The API returns GeoJSON data along with metadata:
              </p>
              <CodeBlock
                id="response-example"
                language="json"
                code={`{
  "success": true,
  "query": "Find all restaurants within 1km of Central Park",
  "generated_sql": "SELECT ... FROM geo_restaurants ...",
  "result_count": 42,
  "geojson": {
    "type": "FeatureCollection",
    "features": [...]
  },
  "explanation": "Found 42 restaurants within 1km of Central Park.",
  "suggestions": [
    "Filter by cuisine type",
    "Show ratings above 4 stars"
  ],
  "execution_time_ms": 234
}`}
                onCopy={copyToClipboard}
                copied={copiedCode === "response-example"}
              />
            </div>

            {/* API Reference Link */}
            <div className="bg-gradient-to-r from-blue-50 to-indigo-50 rounded-lg border border-blue-200 p-6">
              <div className="flex items-start space-x-4">
                <Book className="h-6 w-6 text-blue-600 flex-shrink-0 mt-1" />
                <div>
                  <h3 className="text-lg font-medium text-gray-900 mb-2">
                    Full API Reference
                  </h3>
                  <p className="text-gray-600 mb-4">
                    Explore all available endpoints, parameters, and response
                    formats in our comprehensive API documentation.
                  </p>
                  <Button asChild>
                    <a
                      href="/api/docs"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      View API Docs
                      <ExternalLink className="h-4 w-4 ml-2" />
                    </a>
                  </Button>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "sdks" && (
          <div className="space-y-8">
            <div>
              <h2 className="text-xl font-semibold text-gray-900 mb-2">
                Official SDKs
              </h2>
              <p className="text-gray-600">
                Use our official SDKs for a better developer experience
              </p>
            </div>

            {/* Python SDK */}
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center space-x-3">
                  <div className="p-2 bg-yellow-100 rounded-lg">
                    <span className="text-2xl">🐍</span>
                  </div>
                  <div>
                    <h3 className="text-lg font-medium text-gray-900">
                      Python SDK
                    </h3>
                    <p className="text-sm text-gray-500">geonl-python</p>
                  </div>
                </div>
                <a
                  href="https://pypi.org/project/geonl/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-blue-600 hover:text-blue-700"
                >
                  PyPI
                  <ExternalLink className="h-3 w-3 inline ml-1" />
                </a>
              </div>

              <p className="text-gray-600 mb-4">
                Full-featured Python SDK with sync and async support.
              </p>

              <div className="space-y-4">
                <CodeBlock
                  id="python-install"
                  language="bash"
                  code="pip install geonl"
                  onCopy={copyToClipboard}
                  copied={copiedCode === "python-install"}
                />

                <CodeBlock
                  id="python-example"
                  language="python"
                  code={`from geonl import GeoNLClient

client = GeoNLClient(api_key="geonl_your_api_key")

# Execute a natural language query
result = client.query("Find hospitals within 5km of downtown Seattle")

print(f"Found {result.result_count} hospitals")
for feature in result.geojson["features"]:
    print(f"  - {feature['properties']['name']}")

# Export to different formats
client.export(result.geojson, "shapefile", "hospitals.zip")`}
                  onCopy={copyToClipboard}
                  copied={copiedCode === "python-example"}
                />
              </div>
            </div>

            {/* JavaScript SDK */}
            <div className="bg-white rounded-lg border border-gray-200 p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center space-x-3">
                  <div className="p-2 bg-yellow-100 rounded-lg">
                    <span className="text-2xl">📦</span>
                  </div>
                  <div>
                    <h3 className="text-lg font-medium text-gray-900">
                      JavaScript/TypeScript SDK
                    </h3>
                    <p className="text-sm text-gray-500">@geonl/sdk</p>
                  </div>
                </div>
                <a
                  href="https://www.npmjs.com/package/@geonl/sdk"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-blue-600 hover:text-blue-700"
                >
                  npm
                  <ExternalLink className="h-3 w-3 inline ml-1" />
                </a>
              </div>

              <p className="text-gray-600 mb-4">
                TypeScript-first SDK for browser and Node.js.
              </p>

              <div className="space-y-4">
                <CodeBlock
                  id="js-install"
                  language="bash"
                  code="npm install @geonl/sdk"
                  onCopy={copyToClipboard}
                  copied={copiedCode === "js-install"}
                />

                <CodeBlock
                  id="js-example"
                  language="typescript"
                  code={`import { GeoNLClient } from "@geonl/sdk";

const client = new GeoNLClient({ apiKey: "geonl_your_api_key" });

// Execute a natural language query
const result = await client.query("Find parks larger than 10 acres");

console.log(\`Found \${result.result_count} parks\`);
result.geojson.features.forEach((feature) => {
  console.log(\`  - \${feature.properties?.name}\`);
});

// Export to GeoJSON
const blob = await client.export(result.geojson, "geojson");`}
                  onCopy={copyToClipboard}
                  copied={copiedCode === "js-example"}
                />
              </div>
            </div>

            {/* REST API */}
            <div className="bg-gray-50 rounded-lg border border-gray-200 p-6">
              <div className="flex items-center space-x-3 mb-4">
                <div className="p-2 bg-gray-200 rounded-lg">
                  <Terminal className="h-5 w-5 text-gray-600" />
                </div>
                <div>
                  <h3 className="text-lg font-medium text-gray-900">
                    REST API
                  </h3>
                  <p className="text-sm text-gray-500">
                    Use directly with any HTTP client
                  </p>
                </div>
              </div>

              <p className="text-gray-600 mb-4">
                Don&apos;t see your language? Use the REST API directly with any HTTP
                client. All endpoints are documented in our OpenAPI spec.
              </p>

              <div className="flex space-x-3">
                <Button variant="outline" asChild>
                  <a
                    href="/api/docs"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <Book className="h-4 w-4 mr-2" />
                    API Reference
                  </a>
                </Button>
                <Button variant="outline" asChild>
                  <a
                    href="/api/openapi.json"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <Code className="h-4 w-4 mr-2" />
                    OpenAPI Spec
                  </a>
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function CodeBlock({
  id,
  language,
  code,
  onCopy,
  copied,
}: {
  id: string;
  language: string;
  code: string;
  onCopy: (code: string, id: string) => void;
  copied: boolean;
}) {
  return (
    <div className="relative">
      <pre className="bg-gray-900 text-gray-100 rounded-lg p-4 overflow-x-auto text-sm">
        <code className={`language-${language}`}>{code}</code>
      </pre>
      <Button
        variant="ghost"
        size="sm"
        className="absolute top-2 right-2 text-gray-400 hover:text-white hover:bg-gray-800"
        onClick={() => onCopy(code, id)}
      >
        {copied ? (
          <Check className="h-4 w-4 text-green-400" />
        ) : (
          <Copy className="h-4 w-4" />
        )}
      </Button>
    </div>
  );
}
