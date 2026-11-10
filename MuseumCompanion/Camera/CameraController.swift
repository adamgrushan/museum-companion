import AVFoundation
import Synchronization

enum CameraError: LocalizedError {
    case noCamera
    case cannotAddInput
    case cannotAddOutput

    var errorDescription: String? {
        switch self {
        case .noCamera: "No back camera is available."
        case .cannotAddInput: "Couldn't connect to the camera."
        case .cannotAddOutput: "Couldn't read frames from the camera."
        }
    }
}

/// Owns the capture session and hands every video frame to `onFrame` on a background queue.
///
/// There is no shutter: identification runs continuously on the live feed, and the
/// frame that produces a confident match becomes the automatically captured photo.
final class CameraController: NSObject, @unchecked Sendable {
    let session = AVCaptureSession()

    private let sessionQueue = DispatchQueue(label: "MuseumCompanion.camera.session")
    private let videoQueue = DispatchQueue(label: "MuseumCompanion.camera.video", qos: .userInitiated)
    private let videoOutput = AVCaptureVideoDataOutput()
    private let frameHandler = Mutex<(@Sendable (Frame) -> Void)?>(nil)
    private var isConfigured = false // only touched on sessionQueue

    static var isAvailable: Bool {
        AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) != nil
    }

    /// Receives frames on a background queue at the camera's frame rate.
    func setFrameHandler(_ handler: (@Sendable (Frame) -> Void)?) {
        frameHandler.withLock { $0 = handler }
    }

    func requestAccess() async -> Bool {
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized: true
        case .notDetermined: await AVCaptureDevice.requestAccess(for: .video)
        default: false
        }
    }

    func start() async throws {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            sessionQueue.async {
                do {
                    try self.configureIfNeeded()
                    if !self.session.isRunning { self.session.startRunning() }
                    continuation.resume()
                } catch {
                    continuation.resume(throwing: error)
                }
            }
        }
    }

    func stop() {
        sessionQueue.async {
            if self.session.isRunning { self.session.stopRunning() }
        }
    }

    private func configureIfNeeded() throws {
        guard !isConfigured else { return }
        guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) else {
            throw CameraError.noCamera
        }

        session.beginConfiguration()
        defer { session.commitConfiguration() }

        // 720p is plenty for recognition and keeps per-frame work low.
        session.sessionPreset = .hd1280x720

        let input = try AVCaptureDeviceInput(device: device)
        guard session.canAddInput(input) else { throw CameraError.cannotAddInput }
        session.addInput(input)

        videoOutput.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
        videoOutput.alwaysDiscardsLateVideoFrames = true
        videoOutput.setSampleBufferDelegate(self, queue: videoQueue)
        guard session.canAddOutput(videoOutput) else { throw CameraError.cannotAddOutput }
        session.addOutput(videoOutput)

        try device.lockForConfiguration()
        if device.isFocusModeSupported(.continuousAutoFocus) { device.focusMode = .continuousAutoFocus }
        if device.isExposureModeSupported(.continuousAutoExposure) { device.exposureMode = .continuousAutoExposure }
        device.unlockForConfiguration()

        isConfigured = true
    }
}

extension CameraController: AVCaptureVideoDataOutputSampleBufferDelegate {
    func captureOutput(_ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer, from connection: AVCaptureConnection) {
        guard let handler = frameHandler.withLock({ $0 }),
              let pixelBuffer = sampleBuffer.imageBuffer else { return }
        // Buffers from the back camera are landscape; `.right` makes them upright for a portrait UI.
        handler(Frame(image: .pixelBuffer(pixelBuffer), orientation: .right, capturedAt: .now))
    }
}
