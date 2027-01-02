import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import gsap from 'gsap'

type ObservatoryMetrics = {
  students: number
  formations: number
  metiers: number
}

type ObservatorySceneProps = {
  metrics: ObservatoryMetrics
}

export default function ObservatoryScene({ metrics }: ObservatorySceneProps) {
  const mountRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const mount = mountRef.current
    if (!mount) return

    // Sans WebGL, WebGLRenderer lève dans l'effet : un error boundary ne
    // rattrape pas les effets et toute l'application devenait blanche.
    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
      })
    } catch {
      mount.textContent = '3D observatory unavailable on this device.'
      return
    }

    const scene = new THREE.Scene()
    scene.fog = new THREE.FogExp2(0xeff6f1, 0.035)

    const camera = new THREE.PerspectiveCamera(
      42,
      mount.clientWidth / mount.clientHeight,
      0.1,
      100
    )
    camera.position.set(0, 0, 10)

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.setSize(mount.clientWidth, mount.clientHeight)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.35
    mount.appendChild(renderer.domElement)

    const world = new THREE.Group()
    scene.add(world)

    scene.add(new THREE.AmbientLight(0xffffff, 1.1))

    const coreLight = new THREE.PointLight(0x8fc7b8, 22, 18)
    coreLight.position.set(0, 0, 2)
    scene.add(coreLight)

    const violetLight = new THREE.PointLight(0xe4572e, 35, 14)
    violetLight.position.set(-4, 2, -2)
    scene.add(violetLight)

    const totalRecords = metrics.students + metrics.formations + metrics.metiers
    const activity = Math.min(1, Math.log10(Math.max(totalRecords, 1)) / 4)

    const coreScale = 0.9 + activity * 0.2
    const coreGeometry = new THREE.IcosahedronGeometry(1.35, 5)
    const coreMaterial = new THREE.MeshPhysicalMaterial({
      color: 0x0f6b5f,
      metalness: 0.65,
      roughness: 0.19,
      transmission: 0.12,
      thickness: 1.5,
      emissive: 0x0f6b5f,
      emissiveIntensity: 0.7 + activity * 0.5,
      clearcoat: 1,
      clearcoatRoughness: 0.15,
    })

    const core = new THREE.Mesh(coreGeometry, coreMaterial)
    core.scale.setScalar(coreScale)
    world.add(core)

    const shell = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.52, 2),
      new THREE.MeshBasicMaterial({
        color: 0x8fc7b8,
        wireframe: true,
        transparent: true,
        opacity: 0.19 + activity * 0.1,
      })
    )
    world.add(shell)

    const rings: THREE.Mesh[] = []

    ;[
      { radius: 2.05, tube: 0.009, color: 0x0f6b5f, rotation: [1.15, 0.2, 0.2] },
      { radius: 2.45, tube: 0.006, color: 0xe4572e, rotation: [0.45, 1.0, 0.8] },
      { radius: 2.85, tube: 0.004, color: 0xf2a541, rotation: [1.8, 0.5, 1.1] },
    ].forEach((item) => {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(item.radius, item.tube, 8, 220),
        new THREE.MeshBasicMaterial({
          color: item.color,
          transparent: true,
          opacity: 0.72,
        })
      )

      ring.rotation.set(...item.rotation as [number, number, number])
      world.add(ring)
      rings.push(ring)
    })

    // Live data nodes: students, formations and career targets.
    const dataNodes = [
      { value: metrics.students, color: 0x0f6b5f, position: [3.25, 0.65, 0] },
      { value: metrics.formations, color: 0xe4572e, position: [-2.8, 1.8, -0.4] },
      { value: metrics.metiers, color: 0xf2a541, position: [-0.5, -3.1, 0.3] },
    ]

    const nodeGroups: THREE.Group[] = []

    dataNodes.forEach((item) => {
      const node = new THREE.Group()
      node.position.set(...item.position as [number, number, number])

      const nodeScale = 0.12 + Math.min(
        0.22,
        Math.log10(Math.max(item.value, 1)) * 0.055
      )

      const sphere = new THREE.Mesh(
        new THREE.SphereGeometry(nodeScale, 32, 32),
        new THREE.MeshStandardMaterial({
          color: item.color,
          emissive: item.color,
          emissiveIntensity: 1.8,
          metalness: 0.25,
          roughness: 0.2,
        })
      )

      const halo = new THREE.Mesh(
        new THREE.TorusGeometry(nodeScale * 1.7, 0.008, 8, 64),
        new THREE.MeshBasicMaterial({
          color: item.color,
          transparent: true,
          opacity: 0.8,
        })
      )
      halo.rotation.x = Math.PI / 2

      node.add(sphere, halo)
      world.add(node)
      nodeGroups.push(node)
    })

    const particleCount = 1800
    const positions = new Float32Array(particleCount * 3)

    for (let i = 0; i < particleCount; i++) {
      const radius = 3.2 + Math.random() * 12
      const theta = Math.random() * Math.PI * 2
      const phi = Math.acos(2 * Math.random() - 1)

      positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta)
      positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta)
      positions[i * 3 + 2] = radius * Math.cos(phi)
    }

    const particleGeometry = new THREE.BufferGeometry()
    particleGeometry.setAttribute(
      'position',
      new THREE.BufferAttribute(positions, 3)
    )

    const particles = new THREE.Points(
      particleGeometry,
      new THREE.PointsMaterial({
        color: 0x5fb3a1,
        size: 0.022,
        transparent: true,
        opacity: 0.8,
        sizeAttenuation: true,
      })
    )
    scene.add(particles)

    const mouse = { x: 0, y: 0 }

    const onPointerMove = (event: PointerEvent) => {
      const rect = mount.getBoundingClientRect()
      mouse.x = ((event.clientX - rect.left) / rect.width - 0.5) * 2
      mouse.y = ((event.clientY - rect.top) / rect.height - 0.5) * 2
    }

    mount.addEventListener('pointermove', onPointerMove)

    const rotationTween = gsap.to(world.rotation, {
      y: Math.PI * 2,
      duration: 42,
      repeat: -1,
      ease: 'none',
    })

    const clock = new THREE.Clock()
    let frameId = 0

    const animate = () => {
      frameId = requestAnimationFrame(animate)

      const elapsed = clock.getElapsedTime()

      core.rotation.y += 0.002
      core.rotation.x = Math.sin(elapsed * 0.25) * 0.08
      shell.rotation.y -= 0.001
      shell.rotation.x += 0.0007

      rings.forEach((ring, index) => {
        ring.rotation.z += (index + 1) * 0.0007
      })

      nodeGroups.forEach((node, index) => {
        node.position.y += Math.sin(elapsed * 1.2 + index * 2) * 0.0015
      })

      particles.rotation.y = elapsed * 0.008
      particles.rotation.x = Math.sin(elapsed * 0.1) * 0.04

      camera.position.x += (mouse.x * 0.32 - camera.position.x) * 0.025
      camera.position.y += (-mouse.y * 0.24 - camera.position.y) * 0.025
      camera.lookAt(0, 0, 0)

      renderer.render(scene, camera)
    }

    animate()

    const onResize = () => {
      const width = mount.clientWidth
      const height = mount.clientHeight
      if (!width || !height) return

      camera.aspect = width / height
      camera.updateProjectionMatrix()
      renderer.setSize(width, height)
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    }

    const resizeObserver = new ResizeObserver(onResize)
    resizeObserver.observe(mount)

    return () => {
      cancelAnimationFrame(frameId)
      rotationTween.kill()
      resizeObserver.disconnect()
      mount.removeEventListener('pointermove', onPointerMove)

      scene.traverse((object) => {
        if (object instanceof THREE.Mesh || object instanceof THREE.Points) {
          object.geometry.dispose()

          const materials = Array.isArray(object.material)
            ? object.material
            : [object.material]

          materials.forEach((material) => material.dispose())
        }
      })

      renderer.dispose()
      if (mount.contains(renderer.domElement)) {
        mount.removeChild(renderer.domElement)
      }
    }
  }, [metrics])

  return <div ref={mountRef} className="observatory-canvas" />
}
