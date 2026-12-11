import Foundation

var counts: [String: Int] = [:]

while let line = readLine() {
    if line.hasPrefix("["), let endIdx = line.firstIndex(of: "]") {
        let startIdx = line.index(after: line.startIndex)
        if startIdx < endIdx {
            let level = String(line[startIdx..<endIdx])
            counts[level, default: 0] += 1
        }
    }
}

for level in counts.keys.sorted() {
    if let count = counts[level] {
        print("\(level):\(count)")
    }
}
