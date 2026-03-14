'use client'
import { useEffect, useRef, useCallback } from 'react'
import { gsap } from 'gsap'

class Vector2D {
    constructor(public x: number, public y: number) {}
    static random(min: number, max: number): number {
        return min + Math.random() * (max - min)
    }
}

class Vector3D {
    constructor(public x: number, public y: number, public z: number) {}
}

class AnimationController {
    private timeline: gsap.core.Timeline
    private time = 0
    private ctx: CanvasRenderingContext2D
    private size: number
    private stars: Star[] = []
    private onComplete?: () => void

    private readonly changeEventTime = 0.32
    private readonly cameraZ = -400
    private readonly cameraTravelDistance = 3400
    private readonly startDotYOffset = 28
    private readonly viewZoom = 100
    private readonly numberOfStars = 5000
    private readonly trailLength = 80

    constructor(canvas: HTMLCanvasElement, ctx: CanvasRenderingContext2D, dpr: number, size: number, onComplete?: () => void) {
        this.ctx = ctx
        this.size = size
        this.onComplete = onComplete
        this.timeline = gsap.timeline()

        const savedRandom = Math.random
        let seed = 1234
        Math.random = () => { seed = (seed * 9301 + 49297) % 233280; return seed / 233280 }
        for (let i = 0; i < this.numberOfStars; i++) {
            this.stars.push(new Star(this.cameraZ, this.cameraTravelDistance))
        }
        Math.random = savedRandom

        // Start from end (time=1) and run backwards to 0
        this.time = 1
        this.timeline.to(this, {
            time: 0,
            duration: 15,
            repeat: -1,
            ease: "none",
            onUpdate: () => {
                this.render()
                // Fire callback once the reverse animation has progressed enough
                if (this.time < 0.65 && this.onComplete) {
                    this.onComplete()
                    this.onComplete = undefined
                }
            }
        })
    }

    public ease(p: number, g: number): number {
        if (p < 0.5) return 0.5 * Math.pow(2 * p, g)
        return 1 - 0.5 * Math.pow(2 * (1 - p), g)
    }

    public easeOutElastic(x: number): number {
        const c4 = (2 * Math.PI) / 4.5
        if (x <= 0) return 0
        if (x >= 1) return 1
        return Math.pow(2, -8 * x) * Math.sin((x * 8 - 0.75) * c4) + 1
    }

    public map(value: number, start1: number, stop1: number, start2: number, stop2: number): number {
        return start2 + (stop2 - start2) * ((value - start1) / (stop1 - start1))
    }

    public constrain(value: number, min: number, max: number): number {
        return Math.min(Math.max(value, min), max)
    }

    public lerp(start: number, end: number, t: number): number {
        return start * (1 - t) + end * t
    }

    public spiralPath(p: number): Vector2D {
        p = this.constrain(1.2 * p, 0, 1)
        p = this.ease(p, 1.8)
        const numberOfSpiralTurns = 6
        const theta = 2 * Math.PI * numberOfSpiralTurns * Math.sqrt(p)
        const r = 170 * Math.sqrt(p)
        return new Vector2D(r * Math.cos(theta), r * Math.sin(theta) + this.startDotYOffset)
    }

    public showProjectedDot(position: Vector3D, sizeFactor: number) {
        const t2 = this.constrain(this.map(this.time, this.changeEventTime, 1, 0, 1), 0, 1)
        const newCameraZ = this.cameraZ + this.ease(Math.pow(t2, 1.2), 1.8) * this.cameraTravelDistance
        if (position.z > newCameraZ) {
            const depth = position.z - newCameraZ
            const x = this.viewZoom * position.x / depth
            const y = this.viewZoom * position.y / depth
            const sw = 400 * sizeFactor / depth
            this.ctx.beginPath()
            this.ctx.arc(x, y, Math.max(sw / 2, 0.5), 0, Math.PI * 2)
            this.ctx.fill()
        }
    }

    public getCameraZ() { return this.cameraZ }
    public getViewZoom() { return this.viewZoom }

    public render() {
        const ctx = this.ctx
        if (!ctx) return

        ctx.fillStyle = 'black'
        ctx.fillRect(0, 0, this.size, this.size)
        ctx.save()
        ctx.translate(this.size / 2, this.size / 2)

        const t1 = this.constrain(this.map(this.time, 0, this.changeEventTime + 0.25, 0, 1), 0, 1)
        const t2 = this.constrain(this.map(this.time, this.changeEventTime, 1, 0, 1), 0, 1)

        ctx.rotate(-Math.PI * this.ease(t2, 2.7))

        // Trail
        for (let i = 0; i < this.trailLength; i++) {
            const f = this.map(i, 0, this.trailLength, 1.1, 0.1)
            const sw = (1.3 * (1 - t1) + 3.0 * Math.sin(Math.PI * t1)) * f
            ctx.fillStyle = 'white'
            const pathTime = t1 - 0.00015 * i
            const position = this.spiralPath(pathTime)
            ctx.beginPath()
            ctx.arc(position.x, position.y, Math.max(sw / 2, 0.3), 0, Math.PI * 2)
            ctx.fill()
        }

        // Stars
        ctx.fillStyle = 'white'
        for (const star of this.stars) {
            star.render(t1, this)
        }

        // Start dot
        if (this.time > this.changeEventTime) {
            const dy = this.cameraZ * this.startDotYOffset / this.viewZoom
            const position = new Vector3D(0, dy, this.cameraTravelDistance)
            this.showProjectedDot(position, 2.5)
        }

        ctx.restore()
    }

    public destroy() { this.timeline.kill() }
}

class Star {
    private dx: number
    private dy: number
    private spiralLocation: number
    private strokeWeightFactor: number
    private z: number
    private angle: number
    private distance: number
    private rotationDirection: number
    private expansionRate: number
    private finalScale: number

    constructor(cameraZ: number, cameraTravelDistance: number) {
        this.angle = Math.random() * Math.PI * 2
        this.distance = 30 * Math.random() + 15
        this.rotationDirection = Math.random() > 0.5 ? 1 : -1
        this.expansionRate = 1.2 + Math.random() * 0.8
        this.finalScale = 0.7 + Math.random() * 0.6
        this.dx = this.distance * Math.cos(this.angle)
        this.dy = this.distance * Math.sin(this.angle)
        this.spiralLocation = (1 - Math.pow(1 - Math.random(), 3.0)) / 1.3
        this.z = Vector2D.random(0.5 * cameraZ, cameraTravelDistance + cameraZ)
        this.z = this.z * 0.7 + (cameraTravelDistance / 2) * 0.3 * this.spiralLocation
        this.strokeWeightFactor = Math.pow(Math.random(), 2.0)
    }

    render(p: number, ctrl: AnimationController) {
        const spiralPos = ctrl.spiralPath(this.spiralLocation)
        const q = p - this.spiralLocation
        if (q <= 0) return

        const dp = ctrl.constrain(4 * q, 0, 1)
        const easing = dp < 0.5 ? Math.pow(dp * 2, 2) * 0.5 : ctrl.easeOutElastic((dp - 0.5) * 2) * 0.5 + 0.5

        let sx: number, sy: number
        if (dp < 0.3) {
            sx = ctrl.lerp(spiralPos.x, spiralPos.x + this.dx * 0.3, easing / 0.3)
            sy = ctrl.lerp(spiralPos.y, spiralPos.y + this.dy * 0.3, easing / 0.3)
        } else if (dp < 0.7) {
            const mid = (dp - 0.3) / 0.4
            const curve = Math.sin(mid * Math.PI) * this.rotationDirection * 1.5
            sx = ctrl.lerp(spiralPos.x + this.dx * 0.3, spiralPos.x + this.dx * 0.7, mid) + (-this.dy * 0.4 * curve * mid)
            sy = ctrl.lerp(spiralPos.y + this.dy * 0.3, spiralPos.y + this.dy * 0.7, mid) + (this.dx * 0.4 * curve * mid)
        } else {
            const fin = (dp - 0.7) / 0.3
            const td = this.distance * this.expansionRate * 1.5
            const sa = this.angle + 1.2 * this.rotationDirection * fin * Math.PI
            sx = ctrl.lerp(spiralPos.x + this.dx * 0.7, spiralPos.x + td * Math.cos(sa), fin)
            sy = ctrl.lerp(spiralPos.y + this.dy * 0.7, spiralPos.y + td * Math.sin(sa), fin)
        }

        const depth = this.z - ctrl.getCameraZ()
        const vx = depth * sx / ctrl.getViewZoom()
        const vy = depth * sy / ctrl.getViewZoom()

        let sizeMul = dp < 0.6 ? 1.0 + dp * 0.2 : ctrl.lerp(1.2, this.finalScale, (dp - 0.6) / 0.4)
        ctrl.showProjectedDot(new Vector3D(vx, vy, this.z), 8.5 * this.strokeWeightFactor * sizeMul)
    }
}

interface SpiralAnimationProps {
    onAnimationReady?: () => void
    opacity?: number
}

export function SpiralAnimation({ onAnimationReady, opacity = 0.3 }: SpiralAnimationProps) {
    const canvasRef = useRef<HTMLCanvasElement>(null)
    const animationRef = useRef<AnimationController | null>(null)
    const containerRef = useRef<HTMLDivElement>(null)

    const setupCanvas = useCallback(() => {
        const canvas = canvasRef.current
        const container = containerRef.current
        if (!canvas || !container) return

        const ctx = canvas.getContext('2d')
        if (!ctx) return

        if (animationRef.current) {
            animationRef.current.destroy()
        }

        const dpr = window.devicePixelRatio || 1
        const w = container.clientWidth
        const h = container.clientHeight
        const size = Math.max(w, h)

        canvas.width = size * dpr
        canvas.height = size * dpr
        canvas.style.width = `${w}px`
        canvas.style.height = `${h}px`
        ctx.scale(dpr, dpr)

        animationRef.current = new AnimationController(canvas, ctx, dpr, size, onAnimationReady)
    }, [onAnimationReady])

    useEffect(() => {
        setupCanvas()
        const handleResize = () => setupCanvas()
        window.addEventListener('resize', handleResize)
        return () => {
            window.removeEventListener('resize', handleResize)
            animationRef.current?.destroy()
        }
    }, [setupCanvas])

    return (
        <div ref={containerRef} className="absolute inset-0 w-full h-full" style={{ opacity }}>
            <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" />
        </div>
    )
}
