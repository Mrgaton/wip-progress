"""Connected scenery modules for the Glacine narrative difficulty.

Lengths are Noodle wall units. Paths use a bottom-centre front pivot.
All pieces in one cell share the same depth motion, including their seams.
"""
from math import hypot

GREEN = (.18,.82,.59)
TEAL = (.11,.53,.52)
ICE = (.67,.89,.97)
RUST = (.64,.21,.15)
RED = (.87,.19,.24)
LAMP = (.96,.57,.23)
GOLD = (.89,.72,.45)
BLUE = (.19,.45,.83)
WATER = (.12,.44,.69)
LILAC = (.59,.35,.81)
PINK = (.83,.30,.58)
ASPHALT = (.12,.19,.25)
SLATE = (.21,.28,.36)
BASALT = (.29,.33,.41)
STONE = (.39,.45,.49)
SHALE = (.41,.29,.27)
TIMBER = (.37,.23,.17)
IRON = (.29,.29,.38)
WIP_START = 767
PREFIX = 'espacio-'


class Cell:
    def __init__(self,story,start,end,name,drift=2.2):
        self.story,self.start,self.end=story,start,end
        self.group=PREFIX+name
        self.drift=drift

    def block(self,x,y,z,width,height,depth,color,opacity=.67):
        self.story.plane(self.start,self.end,x,y,width,height,z,color,self.group,
                         opacity=opacity,depth=depth,approach=3.0,depart=-self.drift,
                         fade=.83)

    def edge(self,a,b,z,depth,thick,color,opacity=.72):
        # Extend each beam into the next at the seams. The overlap is tiny
        # and stays perpendicular to the beam, independent of its rotation.
        dx,dy=b[0]-a[0],b[1]-a[1]
        q=.10/hypot(dx,dy)
        a=(a[0]-dx*q,a[1]-dy*q)
        b=(b[0]+dx*q,b[1]+dy*q)
        self.story.line(self.start,self.end,a,b,z,color,self.group,thick=thick,
                        depth=depth,opacity=opacity,approach=3.0,depart=-self.drift,fade=.83)

    def profile(self,points,z,depth,thickness,colors,opacity=.70):
        for i,(a,b) in enumerate(zip(points,points[1:])):
            self.edge(a,b,z,depth,thickness[i%len(thickness)],colors[i%len(colors)],opacity)

    def fade_on(self,beat,duration):
        self.story.animate(beat,self.group,duration,dissolve=[[.38,0],[1,.20],[.79,1,'easeOutQuad']])


def mirror(points,side):
    return [(x*side,y) for x,y in points]


def floor(cell,z,depth,palette,wide=False):
    for side in (-1,1):
        cell.block(side*4.52,-.96,z,3.8,.47,depth,palette[0],.83)
        cell.block(side*2.83,-.55,z,.21,.17,depth,palette[1],.76)
        if wide:
            cell.block(side*6.86,-1.23,z,1.05,.74,depth,palette[0],.64)


def street(cell,index):
    # Height, set-back and length are set per building, not scaled by distance.
    heights=((2.85,5.55,3.65),(4.18,3.25,5.80),(5.15,3.67,4.35))
    for j,(z,depth) in enumerate(((12,8.35),(20.4,8.85),(29.2,10.5))):
        floor(cell,z,depth,(ASPHALT,TEAL),True)
        for side in (-1,1):
            kind=(index+j+(side>0))%3
            x=side*(6.55+.24*((kind+j)%3))
            h=heights[kind][j]
            w=(2.45,3.10,2.77)[kind]
            cell.block(x,-.57,z+.42,w,h,depth-.8,(SLATE,ASPHALT,BASALT)[kind],.82)
            cell.block(x,h-.63,z+.23,w+.31,.22,depth-.32,TEAL,.80)
            for row in range(2 if h<4 else 3):
                for column in range(2):
                    cell.block(x+(column-.5)*.8,.45+row*1.1,z+.13,.34,.40,.22,
                               LAMP if (row+column+kind)%3 else GREEN,.87)
            if kind==1:
                cell.block(side*4.83,1.74,z+1.5,.20,1.3,1.10,LAMP,.88)


def shutters(cell,index,heavy=False):
    # A roof plate spans the whole passage; each bay keeps a clear note corridor.
    for j,(z,depth) in enumerate(((12,9.3),(21.2,9.5),(30.6,10.1))):
        floor(cell,z,depth,(IRON,LAMP if heavy else RED))
        top=5.65+(.70 if (j+index)%2==0 else .04)
        cell.block(0,top,z,10.70,.69,depth,IRON,.78)
        cell.block(0,top-.10,z+.05,10.1,.16,.48,RED if heavy else LAMP,.84)
        for side in (-1,1):
            x=side*(5.17+(.28 if heavy else .15)*((index+j)%2))
            cell.block(x,-.45,z+.3,1.10,top+.51,depth-.4,RUST,.73)
            a=(side*3.93,top-.83)
            b=(side*5.55,top+.45)
            cell.edge(a,b,z,.88,.40,LAMP if j%2==0 else RED,.73)
            for slot in range(2+(j%2==0)):
                cell.block(x-side*.46,1.24+slot*1.02,z-.10,.36,.33,1.78,RED,.83)


def cave(cell,index,wet=False):
    # Cross sections alternate stone shelves and an uneven crown. The beams
    # are deep enough to touch the beam faces in neighbouring depth slices.
    for j,(z,depth) in enumerate(((12,9.7),(21.6,9.7),(31.2,10.0))):
        phase=(index+j)%4
        floor(cell,z,depth,(SLATE,WATER if wet else TEAL),True)
        r=[5.62,5.16,6.1,5.46][phase]
        l=[5.09,5.63,5.47,6.09][phase]
        high=[6.62,7.25,7.08,6.86][phase]
        left=[(-8.35,-.67),(-l-.79,.87),(-l,3.50),(-4.27,5.72),(-2.01,high)]
        right=[(2.42,high-.48),(4.16,5.63),(r,3.69),(r+.50,1.38),(8.48,-.64)]
        cell.profile(left,z,depth,(1.13,.91,1.10,.90),(SHALE,BASALT,SLATE),.80)
        cell.profile([left[-1],(-.11,high+.35),right[0]],z,depth,(.68,.74),
                     (BASALT,STONE),.81)
        cell.profile(right,z,depth,(1.12,.86,.98,1.09),(SLATE,STONE,SHALE),.78)
        for side in (-1,1):
            x=side*(5.55+.33*((phase+(side>0))%3))
            cell.edge((x,.23),(x+side*.37,1.16+.42*(j%2)),z+.55,1.9,
                      .29,WATER if wet else GREEN,.80)
            if (phase+j)%2==0:
                cell.edge((side*3.8,6.20),(side*3.92,4.83),z+2.25,1.88,
                          .34,WATER if wet else SHALE,.65)


def arena(cell,index):
    # Low stone ring and angled tiers; the top is deliberately open for text.
    for j,(z,depth) in enumerate(((12,8.9),(20.8,9.5),(30.2,10.0))):
        floor(cell,z,depth,(SHALE,LAMP))
        for side in (-1,1):
            tiers=3+(index+j)%2
            for tier in range(tiers):
                cell.block(side*(4.42+1.21*tier),-.4+.82*tier,z,.98,
                           1.05+(tier%2)*.14,depth,IRON if tier%2 else RUST,.74)
            cell.block(side*(4.02+(j%2)*.42),-.44,z+.5,.50,3.15,.59,IRON,.84)
            for y in (.63,1.66,2.77):
                cell.block(side*4.26,y,z+.25,.19,.13,depth-.55,LAMP if j==0 else RED,.89)
            cell.block(side*(7.04+.56*(j%2)),2.84,z+1.25,1.22,.16,2.87,PINK,.80)


def brickwork(cell,index,after_break):
    for j,(z,depth) in enumerate(((12,8.3),(20.25,9.05),(29.25,9.55))):
        floor(cell,z,depth,(SHALE,RED))
        for side in (-1,1):
            for row in range(5):
                if after_break and side==1 and j<2 and row in (2,3):
                    continue
                x=side*(5.12+.25*((index+row+j)%2))
                y=-.28+row*.88
                cell.block(x,y,z+.26*(row%2),1.82,.81,depth-.35*(row%2),
                           (RUST,SHALE,IRON)[(row+j)%3],.76)
            if not after_break:
                cell.edge((side*4.37,3.79),(side*6.35,5.52),z+.14,depth,
                          .61,LAMP,.68)
            else:
                cell.edge((side*5.13,4.11),(side*6.41,4.68),z+.61,.89,
                          .38,RED,.79)


def drain(cell,index):
    # Flatten the arch above the high note row without giving up a real roof.
    for j,(z,depth) in enumerate(((12,9.65),(21.57,9.65),(31.14,9.65))):
        floor(cell,z,depth,(IRON,WATER),True)
        profile=[(-6.34,-.53),(-5.71,2.83),(-4.50,4.7),(-2.45,5.65),
                 (2.34,5.72),(4.52,4.89),(5.86,2.58),(6.37,-.52)]
        cell.profile(profile,z,depth,(.61,.71,.64,.58),(SLATE,TEAL,IRON,BASALT),.77)
        for side in (-1,1):
            cell.block(side*4.69,.13,z+.15,.81,.19,depth-.2,WATER,.64)
            for rib in range(2+(j+index)%2):
                cell.block(side*(4.04+rib*.73),.15,z+.38+rib*.34,
                           .21,2.10+.28*rib,.31,TEAL,.83)
        cell.block(0,5.41,z+1+.45*((j+index)%3),2.11,.16,1.68,GREEN,.64)


def tavern(cell,index):
    # Small amber lamps, wood posts and ceiling beams around the story props.
    for j,(z,depth) in enumerate(((14,8.8),(22.7,9.1),(31.7,10.2))):
        floor(cell,z,depth,(TIMBER,LAMP))
        for side in (-1,1):
            for plank in range(4):
                cell.block(side*(6.35+.3*(plank%2)),-.38+plank*.96,z+.11*(plank%2),
                           1.11,.85,depth,TIMBER if plank%2 else SHALE,.73)
            cell.block(side*5.28,-.48,z+.26,.55,6.23,.86,TIMBER,.89)
            cell.edge((side*5.24,4.38),(side*3.03,6.35),z+.38,.64,.36,TIMBER,.86)
            cell.block(side*4.83,3.39,z+.09,.36,.43,.48,LAMP,.92)
        cell.block(0,7.15,z+.20,11.50,.43,.88,TIMBER,.86)
        cell.block(0,7.50,z+1.1,8.9,.51,depth-.7,IRON,.59)


def geode(cell,index):
    colors=(BLUE,LILAC,TEAL,PINK,ICE)
    for j,(z,depth) in enumerate(((12,8.8),(20.72,9.1),(29.75,10.0))):
        floor(cell,z,depth,(SLATE,colors[(index+j)%5]),True)
        roof=[(-7.93,3.10),(-5.63,6.31),(-3.52,7.75),(.72,8.15),
              (4.38,7.52),(6.69,5.53),(8.28,2.82)]
        cell.profile(roof,z,depth,(.81,.94,.55),(SLATE,BASALT,IRON),.72)
        for side in (-1,1):
            for i in range(2+(j+index)%2):
                x=side*(4.60+i*1.29+.17*j)
                h=(2.36,3.47,4.69,3.25)[(index+j+i+(side>0))%4]
                dz=(i+1)*1.25
                a=(x,-.56)
                b=(x+side*(.42+.16*i),h)
                cell.edge(a,b,z+dz,1.65+.22*i,1.0+.25*i,colors[(index+i+j)%5],.83)
                cell.edge((b[0]+side*.12,b[1]-.12),(b[0]+side*.34,b[1]+.63),
                          z+dz+.04,1.02,.52,ICE,.92)
            if (j+index)%2==0:
                cell.edge((side*3.01,7.41),(side*3.65,5.68),z+2.2,2.09,.57,
                          colors[(index+3)%5],.79)


def gorge(cell,index,weapon=False):
    # The rail bed crosses a valley. Supports run downwards; rails and light
    # bars in the depth direction create motion through the view.
    for j,(z,depth) in enumerate(((12,9.9),(21.8,9.8),(31.5,10.1))):
        floor(cell,z,depth,(IRON,ICE if weapon else GREEN),True)
        for side in (-1,1):
            x=side*(5.83+.28*((index+j+(side>0))%3))
            cell.block(x,-1.49,z+.24,1.48,2.92+.83*((j+index)%3),depth-.1,SLATE,.74)
            cell.edge((side*8.13,3.02),(side*9.32,7.08),z+.75,depth-.55,.66,
                      TEAL if (j+index)%2 else LILAC,.67)
            cell.block(side*3.43,-.22,z+.51,.21,.13,depth-.75,ICE if weapon else BLUE,.91)
            for i in range(3):
                rail_z=z+.51+i*2.38
                cell.block(side*(4.45+.35*(i%2)),-.69,rail_z,2.42,.19,.53,IRON,.88)
                if (i+j+index)%3==0:
                    cell.block(x+side*.56,1.65,rail_z+.26,.38,1.28,.31,GREEN,.85)


def finale(cell,index):
    for j,(z,depth) in enumerate(((12,9.4),(21.3,9.45),(30.65,9.75))):
        floor(cell,z,depth,(ASPHALT,LILAC if j!=1 else ICE))
        for side in (-1,1):
            x=side*(5.14+.66*((index+j)%3))
            cell.edge((x,-.58),(x+side*2.48,6.92),z+.11,depth-.14,1.07,
                      IRON,.76)
            cell.edge((x+side*.37,7.14),(side*1.08,8.11),z+.62,depth-.58,.54,
                      LILAC if (index+j)%2 else BLUE,.79)
            for i in range(2):
                cell.block(side*(4.30+1.47*i),-1.11,z+2.4+i*2.72,
                           1.52,.38,1.57,ICE if i else GREEN,.79)


def bulkhead(cell,index):
    # Successive lower crossbeams tighten the approach before the track opens.
    for j,(z,depth,top) in enumerate(((12,8.8,6.35),(20.7,9.0,5.75),(29.6,9.1,5.10))):
        floor(cell,z,depth,(IRON,PINK))
        cell.block(0,top,z,10.6,.68,depth,IRON,.84)
        for side in (-1,1):
            x=side*(5.42-.35*j)
            cell.block(x,-.45,z+.3,1.52,top+.7,depth-.5,SLATE,.83)
            cell.edge((side*3.35,top-.12),(side*5.58,top+1.00),z-.06,.91,
                      .51,LILAC if j!=2 else RED,.83)
            cell.block(side*4.50,2.1,z+.02,.46,.91,.35,LAMP if j!=2 else RED,.90)


# Phrase boundaries from the lyric sheet, refined by the local OGG and the
# existing mapping bookmarks. The 767–795 music-only WIP interval stays clear.
SECTIONS=(
    (3,75,'calle',street,(8,24.8,36,54)),
    (75,139,'compuertas',shutters,(75,93,106.95,130.98)),
    (139,247,'cueva',cave,(139,162.99,202.98,219,232.5)),
    (247,299,'arena',arena,(251.07,267,291)),
    (299,315,'ladrillos',lambda c,i: brickwork(c,i,False),(299,)),
    (315,331,'boquete',lambda c,i: brickwork(c,i,True),(315,)),
    (331,395,'desague',drain,(331,363,379)),
    (395,459,'taberna',tavern,(395,443,)),
    (459,587,'geoda',geode,(459,483,515,547,571)),
    (587,651,'carga',lambda c,i: shutters(c,i,True),(587,595,603,611,619,635,643)),
    (651,667,'cuello',bulkhead,(655,)),
    (667,747,'viaducto',gorge,(667,687,700,721,731)),
    (747,767,'viaducto-onda',lambda c,i: gorge(c,i,True),(747,)),
    (795,819,'compuertas-finales',lambda c,i: shutters(c,i,True),(795,811)),
    (819,859,'cierre',finale,(819,827,843,)),
)


def build_architecture(story):
    for start,end,key,draw,cues in SECTIONS:
        # Relayout on larger musical phrases. Short reverb overlap with the next
        # module is built into the individual fades rather than drifting offsets.
        boundaries = [start]+[x for x in cues if start+12<=x<=end-8]+[end]
        while any(b-a>29 for a,b in zip(boundaries,boundaries[1:])):
            largest=max(range(len(boundaries)-1),key=lambda i:boundaries[i+1]-boundaries[i])
            boundaries.insert(largest+1,round((boundaries[largest]+boundaries[largest+1])/2,3))
        for i,(a,b) in enumerate(zip(boundaries,boundaries[1:])):
            cell=Cell(story,a,min(end,b+1.35),f'{key}-{i}',2.30 if key in ('cueva','geoda','desague') else 2.85)
            draw(cell,i)
            for beat in cues:
                if a<=beat<b:
                    cell.fade_on(beat,.90 if key=='carga' else 1.65)


def validate_architecture(walls,events):
    from math import cos,radians,sin

    def hits_playfield(points):
        # Convex polygon vs the 4x3 play field with padding. Test both polygons'
        # separating axes to keep slanted roof beams out of the note window.
        play=[(-2.35,-.12),(2.35,-.12),(2.35,3.55),(-2.35,3.55)]
        for polygon in (play,points):
            for a,b in zip(polygon,polygon[1:]+polygon[:1]):
                axis=(b[1]-a[1],a[0]-b[0])
                pa=[x*axis[0]+y*axis[1] for x,y in play]
                pb=[x*axis[0]+y*axis[1] for x,y in points]
                if max(pa)<min(pb) or max(pb)<min(pa):
                    return False
        return True

    names={track for w in walls for track in w['customData']['track'] if track.startswith(PREFIX)}
    assert all(not ({'offsetPosition','scale','localRotation'}&set(e['d'])) for e in events if e['d']['track'] in names)
    errors=[]
    for wall in walls:
        cd=wall['customData']
        groups=[track for track in cd['track'] if track.startswith(PREFIX)]
        if not groups:
            continue
        x,y=cd['coordinates']
        x+=.5
        w,h,depth=cd['size']
        angle=radians(cd['localRotation'][2])
        points=[(x+cos(angle)*u-sin(angle)*v,y+sin(angle)*u+cos(angle)*v)
                for u,v in ((-w/2,0),(w/2,0),(w/2,h),(-w/2,h))]
        if hits_playfield(points):
            errors.append((groups[0],wall['b'],list(zip(*points))))
        assert all(abs(q[0])<12 and -2.2<q[1]<12 for q in points)
        assert all(8<=p[2] and p[2]+depth<52 for p in cd['animation']['definitePosition'])
    if errors:
        raise ValueError(f'{len(errors)} walls enter the padded play window. First: {errors[:4]}')
