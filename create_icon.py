from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pathlib import Path
import math

S = 512
im = Image.new("RGBA", (S, S), (12, 20, 27, 255))
px = im.load()
for y in range(S):
    for x in range(S):
        d = math.sqrt((x-250)**2 + (y-235)**2) / 390
        glow = max(0, 1-d) * 0.18
        px[x,y] = (int(8+2*glow), int(17+45*glow), int(24+52*glow), 255)

# Rounded graphite tile and subtle cyan border.
mask = Image.new("L", (S,S), 0)
md = ImageDraw.Draw(mask)
md.rounded_rectangle((12,12,500,500), radius=92, fill=255)
im.putalpha(mask)
draw = ImageDraw.Draw(im)
draw.rounded_rectangle((15,15,497,497), radius=88, outline=(34,214,220,255), width=7)

# Neon halo behind the mark.
glow = Image.new("RGBA", (S,S), (0,0,0,0))
gd = ImageDraw.Draw(glow)
gd.ellipse((65,65,447,447), outline=(0,225,230,190), width=16)
glow = glow.filter(ImageFilter.GaussianBlur(20))
im = Image.alpha_composite(im, glow)
draw = ImageDraw.Draw(im)

# Stylized F with a metallic face and cyan neon edge.
pts = [(132,105),(390,105),(362,166),(210,166),(195,228),(345,228),(318,289),(177,289),(140,390),(78,390)]
draw.polygon(pts, fill=(15,35,45,255), outline=(0,238,235,255))
draw.line(pts+[pts[0]], fill=(45,239,235,255), width=11, joint="curve")
inner = [(151,125),(358,125),(342,148),(194,148),(174,247),(326,247),(310,270),(160,270),(122,370),(105,370)]
draw.polygon(inner, fill=(185,205,214,255))
draw.line(inner+[inner[0]], fill=(236,250,250,255), width=4, joint="curve")

# Download arrow and tray.
draw.line((256,292,256,374), fill=(0,242,235,255), width=24)
draw.polygon([(205,348),(256,404),(307,348)], fill=(0,225,225,255), outline=(225,255,255,255))
draw.rounded_rectangle((170,408,342,438), radius=10, outline=(215,235,242,255), width=12)
draw.line((184,454,328,454), fill=(0,220,220,255), width=5)

# Film perforations on both sides.
for x in range(58,126,22):
    draw.rounded_rectangle((x,300,x+10,316), radius=3, fill=(70,208,215,255))
for x in range(386,454,22):
    draw.rounded_rectangle((x,300,x+10,316), radius=3, fill=(70,208,215,255))

im = im.convert("RGB")
im.save(Path(__file__).with_name("flimbo.ico"), format="ICO",
        sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
