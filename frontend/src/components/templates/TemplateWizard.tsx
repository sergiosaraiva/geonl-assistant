"use client";

import { useState, useCallback, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { useTemplateDetail, useExecuteTemplate } from "@/hooks/useTemplates";
import type {
  TemplateDetail,
  TemplateStep,
  StepOption,
  TemplateExecution,
} from "@/types";

interface TemplateWizardProps {
  templateSlug: string;
  onComplete?: (execution: TemplateExecution) => void;
  onCancel?: () => void;
}

interface WizardStepProps {
  step: TemplateStep;
  value: unknown;
  onChange: (value: unknown) => void;
  error?: string;
}

function WizardStep({ step, value, onChange, error }: WizardStepProps) {
  const renderInput = () => {
    switch (step.type) {
      case "input":
        return (
          <Input
            placeholder={step.placeholder || `Enter ${step.title.toLowerCase()}...`}
            value={(value as string) || ""}
            onChange={(e) => onChange(e.target.value)}
            className={error ? "border-destructive" : ""}
          />
        );

      case "number":
        return (
          <Input
            type="number"
            placeholder={step.placeholder || `Enter ${step.title.toLowerCase()}...`}
            value={(value as number) ?? step.default_value ?? ""}
            onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
            min={step.validation?.min_value}
            max={step.validation?.max_value}
            className={error ? "border-destructive" : ""}
          />
        );

      case "select":
        return (
          <div className="space-y-2">
            {step.options?.map((option: StepOption) => (
              <Card
                key={option.value}
                className={`p-3 cursor-pointer transition-all ${
                  value === option.value
                    ? "border-primary bg-primary/5"
                    : "hover:bg-muted/50"
                }`}
                onClick={() => onChange(option.value)}
              >
                <div className="flex items-center gap-3">
                  <div
                    className={`w-4 h-4 rounded-full border-2 flex items-center justify-center ${
                      value === option.value
                        ? "border-primary bg-primary"
                        : "border-muted-foreground"
                    }`}
                  >
                    {value === option.value && (
                      <div className="w-2 h-2 rounded-full bg-white" />
                    )}
                  </div>
                  <div>
                    <p className="font-medium">{option.label}</p>
                    {option.description && (
                      <p className="text-sm text-muted-foreground">
                        {option.description}
                      </p>
                    )}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        );

      case "multi_select":
        const selectedValues = (value as string[]) || [];
        return (
          <div className="space-y-2">
            {step.options?.map((option: StepOption) => {
              const isSelected = selectedValues.includes(option.value);
              return (
                <Card
                  key={option.value}
                  className={`p-3 cursor-pointer transition-all ${
                    isSelected
                      ? "border-primary bg-primary/5"
                      : "hover:bg-muted/50"
                  }`}
                  onClick={() => {
                    if (isSelected) {
                      onChange(selectedValues.filter((v) => v !== option.value));
                    } else {
                      onChange([...selectedValues, option.value]);
                    }
                  }}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-4 h-4 rounded border-2 flex items-center justify-center ${
                        isSelected
                          ? "border-primary bg-primary"
                          : "border-muted-foreground"
                      }`}
                    >
                      {isSelected && (
                        <svg
                          className="w-3 h-3 text-white"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                        >
                          <path
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            strokeWidth={3}
                            d="M5 13l4 4L19 7"
                          />
                        </svg>
                      )}
                    </div>
                    <div>
                      <p className="font-medium">{option.label}</p>
                      {option.description && (
                        <p className="text-sm text-muted-foreground">
                          {option.description}
                        </p>
                      )}
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        );

      case "map_select":
        return (
          <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] flex items-center justify-center">
            <div className="text-center text-muted-foreground">
              <svg
                className="w-12 h-12 mx-auto mb-2"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M9 20l-5.447-2.724A1 1 0 013 16.382V5.618a1 1 0 011.447-.894L9 7m0 13l6-3m-6 3V7m6 10l4.553 2.276A1 1 0 0021 18.382V7.618a1 1 0 00-.553-.894L15 4m0 13V4m0 0L9 7"
                />
              </svg>
              <p className="font-medium">Draw on map to select area</p>
              <p className="text-sm">
                {step.geometry_type === "polygon" && "Draw a polygon to define your area"}
                {step.geometry_type === "circle" && "Draw a circle to define your area"}
                {step.geometry_type === "rectangle" && "Draw a rectangle to define your area"}
                {step.geometry_type === "point" && "Click to place a point"}
              </p>
              {value && (
                <Badge className="mt-2" variant="secondary">
                  Area selected
                </Badge>
              )}
            </div>
          </div>
        );

      case "location_select":
        return (
          <div className="border rounded-lg p-4 bg-muted/20 min-h-[200px] flex items-center justify-center">
            <div className="text-center text-muted-foreground">
              <svg
                className="w-12 h-12 mx-auto mb-2"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"
                />
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"
                />
              </svg>
              <p className="font-medium">Click on map to select location</p>
              <p className="text-sm">Click anywhere on the map to place a marker</p>
              {value && (
                <Badge className="mt-2" variant="secondary">
                  Location selected
                </Badge>
              )}
            </div>
          </div>
        );

      case "layer_select":
        return (
          <div className="border rounded-lg p-4 bg-muted/20">
            <p className="text-muted-foreground text-center">
              Layer selection will appear here
            </p>
          </div>
        );

      case "confirmation":
        return (
          <div className="border rounded-lg p-4 bg-green-50 border-green-200">
            <p className="text-green-800">
              {step.description || "Review your selections and click Execute to proceed."}
            </p>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="space-y-2">
      <Label className="text-base font-medium">{step.title}</Label>
      {step.description && (
        <p className="text-sm text-muted-foreground">{step.description}</p>
      )}
      {renderInput()}
      {error && <p className="text-sm text-destructive">{error}</p>}
    </div>
  );
}

export function TemplateWizard({
  templateSlug,
  onComplete,
  onCancel,
}: TemplateWizardProps) {
  const { data: template, isLoading, error } = useTemplateDetail(templateSlug);
  const executeMutation = useExecuteTemplate();

  const [currentStepIndex, setCurrentStepIndex] = useState(0);
  const [inputs, setInputs] = useState<Record<string, unknown>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});

  const visibleSteps = useMemo(() => {
    if (!template?.definition?.steps) return [];
    return template.definition.steps.filter((step) => {
      if (!step.show_if) return true;
      return Object.entries(step.show_if).every(
        ([field, expectedValue]) => inputs[field] === expectedValue
      );
    });
  }, [template, inputs]);

  const currentStep = visibleSteps[currentStepIndex];
  const isLastStep = currentStepIndex === visibleSteps.length - 1;
  const isFirstStep = currentStepIndex === 0;

  const handleInputChange = useCallback((field: string, value: unknown) => {
    setInputs((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => ({ ...prev, [field]: "" }));
  }, []);

  const validateCurrentStep = useCallback(() => {
    if (!currentStep) return true;

    const validation = currentStep.validation;
    const value = inputs[currentStep.field];

    if (validation?.required) {
      if (value === undefined || value === null || value === "") {
        setErrors((prev) => ({
          ...prev,
          [currentStep.field]: validation.custom_message || "This field is required",
        }));
        return false;
      }
    }

    if (typeof value === "string" && validation) {
      if (validation.min_length && value.length < validation.min_length) {
        setErrors((prev) => ({
          ...prev,
          [currentStep.field]: `Must be at least ${validation.min_length} characters`,
        }));
        return false;
      }
      if (validation.max_length && value.length > validation.max_length) {
        setErrors((prev) => ({
          ...prev,
          [currentStep.field]: `Must be at most ${validation.max_length} characters`,
        }));
        return false;
      }
    }

    if (typeof value === "number" && validation) {
      if (validation.min_value !== undefined && value < validation.min_value) {
        setErrors((prev) => ({
          ...prev,
          [currentStep.field]: `Must be at least ${validation.min_value}`,
        }));
        return false;
      }
      if (validation.max_value !== undefined && value > validation.max_value) {
        setErrors((prev) => ({
          ...prev,
          [currentStep.field]: `Must be at most ${validation.max_value}`,
        }));
        return false;
      }
    }

    return true;
  }, [currentStep, inputs]);

  const handleNext = useCallback(() => {
    if (validateCurrentStep()) {
      if (isLastStep) {
        // Execute template
        executeMutation.mutate(
          { template_slug: templateSlug, inputs },
          {
            onSuccess: (execution) => {
              onComplete?.(execution);
            },
          }
        );
      } else {
        setCurrentStepIndex((prev) => prev + 1);
      }
    }
  }, [validateCurrentStep, isLastStep, executeMutation, templateSlug, inputs, onComplete]);

  const handleBack = useCallback(() => {
    setCurrentStepIndex((prev) => Math.max(0, prev - 1));
  }, []);

  if (isLoading) {
    return (
      <div className="p-6 space-y-4">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-40 w-full" />
        <div className="flex justify-between">
          <Skeleton className="h-10 w-24" />
          <Skeleton className="h-10 w-24" />
        </div>
      </div>
    );
  }

  if (error || !template) {
    return (
      <div className="p-6 text-center text-destructive">
        <p>Failed to load template</p>
        <Button variant="outline" className="mt-4" onClick={onCancel}>
          Go Back
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="p-4 border-b">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-xl font-semibold">{template.name}</h2>
          <Button variant="ghost" size="sm" onClick={onCancel}>
            <svg
              className="w-5 h-5"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M6 18L18 6M6 6l12 12"
              />
            </svg>
          </Button>
        </div>
        {template.short_description && (
          <p className="text-sm text-muted-foreground">
            {template.short_description}
          </p>
        )}

        {/* Progress */}
        <div className="flex items-center gap-2 mt-4">
          {visibleSteps.map((step, index) => (
            <div
              key={step.id}
              className={`flex-1 h-1 rounded-full ${
                index <= currentStepIndex ? "bg-primary" : "bg-muted"
              }`}
            />
          ))}
        </div>
        <p className="text-xs text-muted-foreground mt-1">
          Step {currentStepIndex + 1} of {visibleSteps.length}
        </p>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto p-6">
        {currentStep && (
          <WizardStep
            step={currentStep}
            value={inputs[currentStep.field]}
            onChange={(value) => handleInputChange(currentStep.field, value)}
            error={errors[currentStep.field]}
          />
        )}
      </div>

      {/* Footer */}
      <div className="p-4 border-t flex justify-between">
        <Button
          variant="outline"
          onClick={isFirstStep ? onCancel : handleBack}
        >
          {isFirstStep ? "Cancel" : "Back"}
        </Button>
        <Button
          onClick={handleNext}
          disabled={executeMutation.isPending}
        >
          {executeMutation.isPending
            ? "Executing..."
            : isLastStep
            ? "Execute"
            : "Next"}
        </Button>
      </div>

      {/* Error display */}
      {executeMutation.isError && (
        <div className="p-4 bg-destructive/10 border-t border-destructive/20">
          <p className="text-sm text-destructive">
            {(executeMutation.error as Error)?.message || "An error occurred"}
          </p>
        </div>
      )}
    </div>
  );
}

export default TemplateWizard;
