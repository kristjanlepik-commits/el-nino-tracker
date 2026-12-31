// Numbered JPEG frames to H.264 MP4 with the Mac's own encoder, since there is no ffmpeg here.
// swiftc -O frames_to_mp4.swift -o frames_to_mp4 && ./frames_to_mp4 <folder> <fps> <out.mp4>
import AVFoundation
import AppKit
let a = CommandLine.arguments, dir = URL(fileURLWithPath: a[1]), fps = Int32(a[2])!, out = URL(fileURLWithPath: a[3])
let files = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil).filter { $0.pathExtension == "jpg" }.sorted { $0.path < $1.path }
func load(_ u: URL) -> CGImage { let s = CGImageSourceCreateWithURL(u as CFURL, nil)!; return CGImageSourceCreateImageAtIndex(s, 0, nil)! }
let w = load(files[0]).width, h = load(files[0]).height
try? FileManager.default.removeItem(at: out)
let writer = try AVAssetWriter(outputURL: out, fileType: .mp4)
writer.shouldOptimizeForNetworkUse = true
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h,
    AVVideoColorPropertiesKey: [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2, AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2, AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2],
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 9_000_000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel, AVVideoMaxKeyFrameIntervalKey: 50]])
let ad = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
writer.add(input); writer.startWriting(); writer.startSession(atSourceTime: .zero)
for (i, f) in files.enumerated() { autoreleasepool {
    while !input.isReadyForMoreMediaData { usleep(2000) }
    var pb: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, ad.pixelBufferPool!, &pb); CVPixelBufferLockBaseAddress(pb!, [])
    let c = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: w, height: h, bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(pb!), space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
    c.draw(load(f), in: CGRect(x: 0, y: 0, width: w, height: h)); CVPixelBufferUnlockBaseAddress(pb!, [])
    if !ad.append(pb!, withPresentationTime: CMTime(value: CMTimeValue(i), timescale: fps)) { print("append failed", writer.error as Any); exit(1) } } }
input.markAsFinished(); let g = DispatchGroup(); g.enter(); writer.finishWriting { g.leave() }; g.wait()
print(writer.status == .completed ? "wrote" : "FAILED \(String(describing: writer.error))", out.path, files.count, "frames", w, "x", h)
