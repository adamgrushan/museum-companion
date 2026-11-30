import AVFoundation
import Synchronization

enum CameraError: LocalizedError {
    case noCamera
    case cannotAddInput
    case cannotAddOutput
    case cannotTakePhoto

    var errorDescription: String? {
        switch self {
        case .noCamera: "No back camera is available."
        case .cannotAddInput: "Couldn't connect to the camera."
        case .cannotAddOutput: "Couldn't read frames from the camera."
        case .cannotTakePhoto: "Couldn't take the photo."
        }
    }
}

/// Owns the capture session. Two modes:
///
/// - `frames`: every video frame goes to the frame handler on a background queue. There is no
///   shutter: identification runs continuously on the live feed, and the frame that produces a
///   confident match becomes the automatically captured photo.
/// - `photo` (Take a Photo to Identify): the preview only, and `capturePhoto()` takes a full photo.
final class CameraController: NSObject, @unchecked Sendable {
    enum Mode: Sendable {
        case frames
        case photo
    }

    let session = AVCaptureSession()

    private let sessionQueue = DispatchQueue(label: "MuseumCompanion.camera.session")
    private let videoQueue = DispatchQueue(label: "MuseumCompanion.camera.video", qos: .userInitiated)
    private let videoOutput = AVCaptureVideoDataOutput()
    private let photoOutput = AVCapturePhotoOutput()
    private let frameHandler = Mutex<(@Sendable (Frame) -> Void)?>(nil)
    /// Photos being taken, kept until they're delivered: the photo output doesn't keep its delegates.
    private let photoCaptures = Mutex<[Int64: PhotoCapture]>([:])
    // Only touched on sessionQueue:
    private var isConfigured = false
    private var device: AVCaptureDevice?
    private var mode: Mode?

    static var isAvailable: Bool {
        AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) != nil
    }

    static var isAuthorized: Bool {
        AVCaptureDevice.authorizationStatus(for: .video) == .authorized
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

    func start(_ mode: Mode = .frames) async throws {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            sessionQueue.async {
                do {
                    try self.configureIfNeeded()
                    try self.use(mode)
                    self.setPreviewsFrozen(false)
                    if !self.session.isRunning { self.session.startRunning() }
                    continuation.resume()
                } catch {
                    continuation.resume(throwing: error)
                }
            }
        }
    }

    /// Stops the camera. With `freezingPreview`, the preview keeps showing its last frame (a
    /// paused camera); `start` brings it back to life.
    func stop(freezingPreview: Bool = false) {
        sessionQueue.async {
            if freezingPreview { self.setPreviewsFrozen(true) }
            if self.session.isRunning { self.session.stopRunning() }
        }
    }

    /// A preview layer whose connection is off holds the last frame it showed.
    private func setPreviewsFrozen(_ frozen: Bool) {
        for connection in session.connections where connection.videoPreviewLayer != nil {
            connection.isEnabled = !frozen
        }
    }

    private func configureIfNeeded() throws {
        guard !isConfigured else { return }
        guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back) else {
            throw CameraError.noCamera
        }

        session.beginConfiguration()
        defer { session.commitConfiguration() }

        let input = try AVCaptureDeviceInput(device: device)
        guard session.canAddInput(input) else { throw CameraError.cannotAddInput }
        session.addInput(input)
        self.device = device

        videoOutput.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
        videoOutput.alwaysDiscardsLateVideoFrames = true
        videoOutput.setSampleBufferDelegate(self, queue: videoQueue)
        photoOutput.maxPhotoQualityPrioritization = .balanced

        try device.lockForConfiguration()
        if device.isFocusModeSupported(.continuousAutoFocus) { device.focusMode = .continuousAutoFocus }
        if device.isExposureModeSupported(.continuousAutoExposure) { device.exposureMode = .continuousAutoExposure }
        device.unlockForConfiguration()

        isConfigured = true
    }

    /// Frames: the video output at 720p, plenty for recognition and light per frame. Photo: the
    /// photo output at the camera's photo size, and no frames (at that size they'd be full-sensor).
    private func use(_ mode: Mode) throws {
        guard mode != self.mode else { return }
        session.beginConfiguration()
        defer { session.commitConfiguration() }
        for output in session.outputs { session.removeOutput(output) }
        switch mode {
        case .frames:
            session.sessionPreset = .hd1280x720
            guard session.canAddOutput(videoOutput) else { throw CameraError.cannotAddOutput }
            session.addOutput(videoOutput)
        case .photo:
            session.sessionPreset = .photo
            guard session.canAddOutput(photoOutput) else { throw CameraError.cannotAddOutput }
            session.addOutput(photoOutput)
            // Up to 12 MP: a 48 MP photo takes longer and is shrunk to 2048 px anyway.
            if let largest = device?.activeFormat.supportedMaxPhotoDimensions
                .filter({ $0.width <= 4032 })
                .max(by: { Int($0.width) * Int($0.height) < Int($1.width) * Int($1.height) }) {
                photoOutput.maxPhotoDimensions = largest
            }
            // Portrait, as the app is: the photo comes out upright.
            if let connection = photoOutput.connection(with: .video), connection.isVideoRotationAngleSupported(90) {
                connection.videoRotationAngle = 90
            }
        }
        self.mode = mode
    }

    /// Takes a photo (in `photo` mode, with the camera running): its file data, HEIC or JPEG.
    func capturePhoto() async throws -> Data {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Data, Error>) in
            sessionQueue.async {
                guard self.session.isRunning, self.mode == .photo else {
                    continuation.resume(throwing: CameraError.cannotTakePhoto)
                    return
                }
                let settings = AVCapturePhotoSettings()
                settings.maxPhotoDimensions = self.photoOutput.maxPhotoDimensions
                settings.photoQualityPrioritization = .balanced
                settings.flashMode = .off
                let id = settings.uniqueID
                // Released once it's delivered, so holding the controller until then is fine.
                let capture = PhotoCapture { result in
                    self.photoCaptures.withLock { $0[id] = nil }
                    continuation.resume(with: result)
                }
                self.photoCaptures.withLock { $0[id] = capture }
                self.photoOutput.capturePhoto(with: settings, delegate: capture)
            }
        }
    }
}

/// One photo being taken: hands its data (or the error) to `completion`, once.
private final class PhotoCapture: NSObject, AVCapturePhotoCaptureDelegate, @unchecked Sendable {
    private let completion: Mutex<(@Sendable (Result<Data, Error>) -> Void)?>

    init(completion: @escaping @Sendable (Result<Data, Error>) -> Void) {
        self.completion = Mutex(completion)
    }

    func photoOutput(_ output: AVCapturePhotoOutput, didFinishProcessingPhoto photo: AVCapturePhoto, error: Error?) {
        let result: Result<Data, Error> = if let error {
            .failure(error)
        } else if let data = photo.fileDataRepresentation() {
            .success(data)
        } else {
            .failure(CameraError.cannotTakePhoto)
        }
        finish(result)
    }

    func photoOutput(_ output: AVCapturePhotoOutput, didFinishCaptureFor resolvedSettings: AVCaptureResolvedPhotoSettings, error: Error?) {
        // Called last for every capture: after a photo was delivered, this does nothing.
        finish(.failure(error ?? CameraError.cannotTakePhoto))
    }

    private func finish(_ result: Result<Data, Error>) {
        let completion = self.completion.withLock { completion in
            defer { completion = nil }
            return completion
        }
        completion?(result)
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
