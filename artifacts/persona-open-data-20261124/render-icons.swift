import AppKit
let specs = [("chicago","paintpalette"),("cleveland","building.columns"),("arxiv","function"),("europepmc","leaf"),("nasa","sparkles"),("loc","map"),("worldbank","globe.asia.australia"),("estat","chart.bar"),("gbif","ladybug"),("nobel","lightbulb")]
let root = URL(fileURLWithPath: CommandLine.arguments[1])
for (index,spec) in specs.enumerated() {
 let image = NSImage(size:NSSize(width:512,height:512))
 image.lockFocus()
 let hue = CGFloat(index) / 14 + 0.47
 let a=NSColor(calibratedHue:hue,saturation:0.65,brightness:0.28,alpha:1)
 let b=NSColor(calibratedHue:hue,saturation:0.55,brightness:0.5,alpha:1)
 NSGradient(starting:a,ending:b)!.draw(in:NSRect(x:0,y:0,width:512,height:512),angle:45)
 NSColor(calibratedWhite:1,alpha:0.08).setFill()
 NSBezierPath(ovalIn:NSRect(x:64,y:64,width:384,height:384)).fill()
 guard let symbol=NSImage(systemSymbolName:spec.1,accessibilityDescription:nil)?.withSymbolConfiguration(.init(pointSize:200,weight:.light)) else { fatalError(spec.1) }
 let tint=NSImage(size:symbol.size);tint.lockFocus();NSColor(calibratedRed:0.98,green:0.91,blue:0.72,alpha:1).set();symbol.draw(at:.zero,from:.zero,operation:.sourceOver,fraction:1);NSRect(origin:.zero,size:symbol.size).fill(using:.sourceAtop);tint.unlockFocus()
 let fit=min(260/tint.size.width,260/tint.size.height);let size=NSSize(width:tint.size.width*fit,height:tint.size.height*fit)
 tint.draw(in:NSRect(x:(512-size.width)/2,y:(512-size.height)/2,width:size.width,height:size.height))
 image.unlockFocus()
 let rep=NSBitmapImageRep(data:image.tiffRepresentation!)!
 try rep.representation(using:.jpeg,properties:[.compressionFactor:0.87])!.write(to:root.appendingPathComponent(spec.0+".jpg"))
}
