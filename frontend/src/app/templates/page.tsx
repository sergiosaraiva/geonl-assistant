"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { TemplateGallery, TemplateWizard } from "@/components/templates";
import type { TemplateSummary } from "@/types";

export default function TemplatesPage() {
  const router = useRouter();
  const [selectedTemplate, setSelectedTemplate] = useState<TemplateSummary | null>(null);

  const handleSelectTemplate = (template: TemplateSummary) => {
    setSelectedTemplate(template);
  };

  const handleCancel = () => {
    setSelectedTemplate(null);
  };

  const handleComplete = () => {
    // Navigate to the results or main page
    router.push("/");
  };

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b">
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold">Analysis Templates</h1>
              <p className="text-muted-foreground">
                Pre-built workflows for common GIS analysis tasks
              </p>
            </div>
            {selectedTemplate && (
              <button
                onClick={handleCancel}
                className="text-sm text-muted-foreground hover:text-foreground"
              >
                Back to gallery
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Content */}
      <main className="container mx-auto px-4 py-6">
        {selectedTemplate ? (
          <div className="max-w-2xl mx-auto bg-card rounded-lg border shadow-sm">
            <TemplateWizard
              templateSlug={selectedTemplate.slug}
              onCancel={handleCancel}
              onComplete={handleComplete}
            />
          </div>
        ) : (
          <TemplateGallery
            onSelectTemplate={handleSelectTemplate}
            showFeatured={true}
          />
        )}
      </main>
    </div>
  );
}
