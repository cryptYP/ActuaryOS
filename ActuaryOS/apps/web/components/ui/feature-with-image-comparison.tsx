'use client';

import { useState } from "react";
import Image from "next/image";
import { Badge } from "@/components/ui/badge";
import { GripVertical } from "lucide-react";

interface FeatureComparisonProps {
  badge?: string;
  title?: string;
  description?: string;
  beforeImage?: string;
  afterImage?: string;
  beforeAlt?: string;
  afterAlt?: string;
}

function Feature({
  badge = "Platform",
  title = "See the Difference",
  description = "Compare risk analytics before and after AI-powered underwriting.",
  beforeImage = "https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=1920&q=80",
  afterImage = "https://images.unsplash.com/photo-1460925895917-afdab827c52f?w=1920&q=80",
  beforeAlt = "Before",
  afterAlt = "After",
}: FeatureComparisonProps) {
  const [inset, setInset] = useState<number>(50);
  const [onMouseDown, setOnMouseDown] = useState<boolean>(false);

  const onMouseMove = (e: React.MouseEvent | React.TouchEvent) => {
    if (!onMouseDown) return;

    const rect = e.currentTarget.getBoundingClientRect();
    let x = 0;

    if ("touches" in e && e.touches && e.touches.length > 0) {
      x = e.touches[0]!.clientX - rect.left;
    } else if ("clientX" in e) {
      x = e.clientX - rect.left;
    }

    const percentage = (x / rect.width) * 100;
    setInset(Math.max(0, Math.min(100, percentage)));
  };

  return (
    <div className="w-full py-20 lg:py-32">
      <div className="container mx-auto px-4">
        <div className="flex flex-col gap-4">
          <div>
            <Badge>{badge}</Badge>
          </div>
          <div className="flex gap-2 flex-col">
            <h2 className="text-3xl md:text-5xl tracking-tighter lg:max-w-xl font-regular text-foreground">
              {title}
            </h2>
            <p className="text-lg max-w-xl lg:max-w-xl leading-relaxed tracking-tight text-muted-foreground">
              {description}
            </p>
          </div>
          <div className="pt-12 w-full">
            <div
              className="relative aspect-video w-full h-full overflow-hidden rounded-2xl select-none border border-border"
              onMouseMove={onMouseMove}
              onMouseUp={() => setOnMouseDown(false)}
              onTouchMove={onMouseMove}
              onTouchEnd={() => setOnMouseDown(false)}
            >
              <div
                className="bg-muted-foreground h-full w-0.5 absolute z-20 top-0 select-none"
                style={{ left: inset + "%" }}
              >
                <button
                  className="bg-foreground text-background rounded hover:scale-110 transition-all w-5 h-10 select-none -translate-y-1/2 absolute top-1/2 -ml-2 z-30 cursor-ew-resize flex justify-center items-center"
                  onTouchStart={(e) => { setOnMouseDown(true); onMouseMove(e); }}
                  onMouseDown={(e) => { setOnMouseDown(true); onMouseMove(e); }}
                  onTouchEnd={() => setOnMouseDown(false)}
                  onMouseUp={() => setOnMouseDown(false)}
                >
                  <GripVertical className="h-4 w-4 select-none" />
                </button>
              </div>
              <Image
                src={beforeImage}
                alt={beforeAlt}
                width={1920}
                height={1080}
                priority
                className="absolute left-0 top-0 z-10 w-full h-full aspect-video rounded-2xl select-none object-cover"
                style={{ clipPath: "inset(0 0 0 " + inset + "%)" }}
              />
              <Image
                src={afterImage}
                alt={afterAlt}
                width={1920}
                height={1080}
                priority
                className="absolute left-0 top-0 w-full h-full aspect-video rounded-2xl select-none object-cover"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export { Feature };
