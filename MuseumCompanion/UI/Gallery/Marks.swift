import SwiftUI

// The two marks a work can carry (BRIEF.md, "Collect vs. like"): the red dot for a work collected
// in person (identified at the museum where it hangs; never a button) and the ink star for a work
// someone likes. A work can have both. No hearts anywhere.

/// The red dot: collected at the museum where the work hangs.
struct RedDot: View {
    enum Size {
        /// 10 pt, on labels.
        case regular
        /// 14 pt
        case large

        var diameter: CGFloat { self == .regular ? 10 : 14 }
    }

    var size: Size = .regular

    var body: some View {
        Circle()
            .fill(.redDot)
            .frame(width: size.diameter, height: size.diameter)
            .accessibilityElement()
            .accessibilityLabel("Collected")
    }
}

/// The highlight star from the kit (a 28 × 24 drawing), fitted into its frame.
struct StarShape: Shape {
    func path(in rect: CGRect) -> Path {
        let points: [CGPoint] = [
            .init(x: 14, y: 2.5), .init(x: 17.2, y: 9.1), .init(x: 24.4, y: 10.1), .init(x: 19.2, y: 15.1),
            .init(x: 20.5, y: 22.3), .init(x: 14, y: 18.9), .init(x: 7.5, y: 22.3), .init(x: 8.8, y: 15.1),
            .init(x: 3.6, y: 10.1), .init(x: 10.8, y: 9.1),
        ]
        let scale = min(rect.width / 28, rect.height / 24)
        let origin = CGPoint(x: rect.midX - 14 * scale, y: rect.midY - 12 * scale)
        var path = Path()
        path.addLines(points.map { CGPoint(x: origin.x + $0.x * scale, y: origin.y + $0.y * scale) })
        path.closeSubpath()
        return path
    }
}

/// The ink star: filled when liked, an outline on the Like button.
struct InkStar: View {
    var isFilled = true

    var body: some View {
        if isFilled {
            StarShape().fill(.ink)
        } else {
            GeometryReader { proxy in
                // The kit's 1.7 stroke, in the star's own 28 × 24 units.
                let scale = min(proxy.size.width / 28, proxy.size.height / 24)
                StarShape().stroke(.ink, style: StrokeStyle(lineWidth: 1.7 * scale, lineJoin: .round))
            }
        }
    }
}

/// The star on a label: a 15 × 14 mark saying the work is liked.
struct LikedMark: View {
    var body: some View {
        InkStar()
            .frame(width: 15, height: 14)
            .accessibilityElement()
            .accessibilityLabel("Liked")
    }
}

/// "☆ Like" / "★ Liked": a plain ink text button on a work's action line.
struct LikeButton: View {
    let isLiked: Bool
    let toggle: () -> Void

    var body: some View {
        Button(action: toggle) {
            HStack(spacing: 8) {
                InkStar(isFilled: isLiked)
                    .frame(width: 17, height: 16)
                Text(isLiked ? "Liked" : "Like")
            }
        }
        .buttonStyle(.inkText)
        .sensoryFeedback(.impact(weight: .light), trigger: isLiked)
        .accessibilityLabel("Like")
        .accessibilityAddTraits(isLiked ? .isSelected : [])
    }
}

#Preview {
    VStack(alignment: .leading, spacing: 20) {
        HStack(spacing: 7) { RedDot(); LikedMark(); RedDot(size: .large) }
        LikeButton(isLiked: false) {}
        LikeButton(isLiked: true) {}
    }
    .padding(24)
    .roomWall(.galleryWhite)
    .onAppear(perform: Newsreader.register)
}
