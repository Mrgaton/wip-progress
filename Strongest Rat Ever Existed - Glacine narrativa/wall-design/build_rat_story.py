"""Build the authored story cut of Strongest Rat Ever Existed."""
import argparse
from collections import defaultdict
from copy import deepcopy
from math import atan2, cos, degrees, hypot, pi, sin
import json
from pathlib import Path
import shutil
import tempfile

MAP = 'ExpertPlusStandard.dat'
GLOBAL = 'story.visibility'
ROAD = (0.12, .48, .46)
MINT = (.22, .88, .61)
CORAL = (.91, .21, .22)
AMBER = (1, .61, .29)
VIOLET = (.61, .37, .88)
BLUE = (.28, .63, .93)
PALE = (.74, .91, .94)
DARK = (.20, .28, .38)
WIP_START, WIP_END = 767, 795
HALF_JUMP = 2


def rounded(values):
    return [round(v, 4) for v in values]


class Story:
    def __init__(self):
        self.walls, self.events = [], []

    def animate(self, beat, group, dur, **props):
        self.events.append(dict(b=beat,t='AnimateTrack',d=dict(track=group,duration=dur,**props)))

    def plane(self, start, end, x, y, w, h, z, color, group, *,
              angle=0, opacity=.84, depth=.38, approach=0, depart=0, fade=.65):
        if start < WIP_START:
            end=min(end,WIP_START)
        if WIP_START<=start<WIP_END or end<=start:
            return
        assert min(z,z+approach,z+depart)>=6.8
        d=end-start
        span=d+2*HALF_JUMP
        def at(b):
            return round((HALF_JUMP+b)/span,6)
        fade=min(fade,d*.39)
        self.walls.append({
            'b':round(start,3),'x':-8 if x<0 else 8,'y':0,'d':round(d,3),'w':1,'h':1,
            'customData':{
                'coordinates':rounded([x-.5,y]),'size':rounded([w,h,depth]),'color':[*color,1],
                'localRotation':[0,0,round(angle,3)],
                'uninteractable':True,'noteJumpMovementSpeed':16,'noteJumpStartBeatOffset':-2,
                'track':[GLOBAL,group],
                'animation':{
                    'definitePosition':[[0,0,z+approach,0],[0,0,z,at(0)],[0,0,z+depart,at(d)],[0,0,z+depart,1]],
                    'dissolve':[[0,0],[0,at(0)],[opacity,at(fade)],[opacity,at(d-fade)],[0,at(d)],[0,1]],
                },
            },
        })

    def line(self,start,end,a,b,z,color,group,*,thick=.28,**props):
        dx,dy=b[0]-a[0],b[1]-a[1]
        if hypot(dx,dy)<.04:
            return
        self.plane(start,end,*a,thick,hypot(dx,dy),z,color,group,angle=degrees(atan2(-dx,dy)),**props)

    def path(self,start,end,points,z,color,group,*,stagger=0,**props):
        for i,(a,b) in enumerate(zip(points,points[1:])):
            self.line(start+i*stagger,end,a,b,z,color,group,**props)

    def move(self,beat,group,dur,start,mid,end):
        self.animate(beat,group,dur,offsetPosition=[[*start,0],[*mid,.32,'easeOutCubic'],[*end,1,'easeInOutSine']])

    def pulse(self,beat,group,dur,high=1,low=.64):
        self.animate(beat,group,dur,dissolve=[[low,0],[high,.11],[low,1,'easeOutQuad']])


def mirror(points, side):
    return [(x*side,y) for x,y in points]


def room(story,start,end,group,palette,style):
    main,trim,shade=palette
    for side in (-1,1):
        for layer,z in enumerate((12,19,29,44)):
            # Use layers with comparable apparent width from the player's viewpoint.
            k=z/17
            profile={
                'street':[(3.9,-.35),(7.7,-.35),(7.7,5.75),(6.1,5.75),(6.1,8.35),(3.1,8.35)],
                'shutter':[(3.32,-.4),(7.9,.85),(8.2,6.20),(6.55,8.9),(2.65,8.2)],
                'arena':[(3.8,-.52),(8.1,-.28),(9.05,2.4),(8.8,5.6),(6.8,8.5),(2.85,8.3)],
                'choir':[(4.12,-.55),(8.65,1.15),(9.0,4.7),(7.65,7.3),(4.1,9.0),(1.6,9.25)],
            }[style]
            points=mirror([(x*k, (y-2.1)*k+2.1) for x,y in profile],side)
            offset=start+layer*.15
            motion = dict(approach=4+layer*.7, depart=-min(4.5+1.2*layer,z-7.8))
            story.path(offset,end,points,z,main if layer in (0,2) else trim,group,
                       thick=(.39 if layer==0 else .30)*k,opacity=.90-.1*layer,fade=.8,depth=.68,**motion)
            # Facade surfaces behind the wire outlines, visible around the note lane.
            story.plane(offset,end,side*(9.17*k),2.1-2.0*k,2.1*k,10.6*k,z+.8,
                        shade,group,opacity=.63-.085*layer,depth=.6,**motion)
            for rail in range(3):
                x=(4.6+.88*rail)*k
                y=(-.19+.57*rail-2.1)*k+2.1
                story.line(offset,end,(side*x,y),(side*(x+k*2.9),y+.30*k),z-.7,
                           trim,group,thick=.21*k,opacity=.59,**motion)
            if style=='street' and layer < 2:
                for window in range(7):
                    column,row=window%2,window//2
                    story.plane(offset+window*.17,end,side*(7.9+column*.74)*k,
                                (1.55+row*1.12-2.1)*k+2.1,.38*k,.53*k,z+.15,
                                ROAD if window%3==0 else AMBER,group,
                                opacity=.44,depth=.24,**motion)
            if style=='choir':
                for ray in range(5):
                    x=(4.50+ray*.68)*k
                    story.line(offset,end,(side*x,(7.1-ray*.53-2.1)*k+2.1),
                               (side*(x+1.25*k),(8.37-ray*.23-2.1)*k+2.1),
                               z+1,trim,group,thick=.17*k,opacity=.68,**motion)


def travel_strip(story,beat,group,color,backward=False,offset=0):
    # Several crosswalk bars flank the note lane and travel in one clear direction.
    for i in range(6):
        z=10 if backward else 32
        for side in (-1,1):
            y=-.30+.06*(i%2)
            story.line(beat+i*.38,beat+i*.38+3.1,
                       (side*(2.85+offset),y),(side*(8.4+offset),y),
                       z,color,group,thick=.28,depth=.73,opacity=.74,fade=.38,
                       approach=0,depart=22 if backward else -22)


def footfalls(story,start,end,group,colors,step=2):
    for i in range(int((end-start)/step)):
        t=start+i*step
        side=(-1,1)[i%2]
        x=side*3.1
        z=12.8+(i%3)*1.75
        # The heel and toe stamps form a directional pair on alternating sides.
        story.plane(t,t+1.30,x,-.25,.84,.29,z,colors[i%len(colors)],group,
                    depth=2.2,opacity=.88,fade=.24,depart=-2)
        story.plane(t+.21,t+1.45,x+side*.36,-.10,.66,.28,z+2.09,colors[i%len(colors)],group,
                    depth=1.5,opacity=.68,fade=.32,depart=-2)


def rush(story,beat,duration,group,palette,mode='out'):
    primary,secondary=palette
    for i,z in enumerate((10,15,22,32,42)):
        delay=i*.32
        if mode=='in':
            delay=(4-i)*.32
        k=z/15
        for side in (-1,1):
            profile=[(3.68,-.55),(6.6,.18),(7.7,5.65),(5.5,8.8),(2.05,9.0)]
            shape=mirror([(x*k,(y-2.1)*k+2.1) for x,y in profile],side)
            story.path(beat+delay,beat+duration+delay,shape,z,primary if i%2==0 else secondary,
                       group,stagger=.105,thick=(.54-.055*i)*k,opacity=.87-.075*i,
                       fade=.39,approach=5,depart=-min(4,z-7),depth=.65)
            story.line(beat+delay+.12,beat+duration+delay,shape[1],shape[3],z+.4,
                       secondary,group,thick=.30*k,opacity=.66,fade=.55)


LETTERS={
'R':('1110','1001','1001','1110','1010','1001','1001'),
'O':('0110','1001','1001','1001','1001','1001','0110'),
'U':('1001','1001','1001','1001','1001','1001','0110'),
'N':('1001','1101','1101','1011','1011','1001','1001'),
'D':('1110','1001','1001','1001','1001','1001','1110'),
'2':('0110','1001','0001','0010','0100','1000','1111'),
'F':('1111','1000','1000','1110','1000','1000','1000'),
'I':('111','010','010','010','010','010','111'),
'G':('0110','1001','1000','1011','1001','1001','0111'),
'H':('1001','1001','1001','1111','1001','1001','1001'),
'T':('11111','00100','00100','00100','00100','00100','00100'),
'!':('1','1','1','1','1','0','1'),
}


def sign(story,text,beat,end,group,color,*,snap=False):
    cell=.48
    widths=[len(LETTERS[c][0])+1 if c!=' ' else 2 for c in text]
    origin=-sum(widths)*cell/2
    for char,width in zip(text,widths):
        if char in LETTERS:
            for i,line in enumerate(LETTERS[char]):
                j=0
                while j<len(line):
                    if line[j]=='0':
                        j+=1
                        continue
                    length=len(line[j:])-len(line[j:].lstrip('1'))
                    entrance=beat if snap else beat+(6-i)*.075
                    story.plane(entrance,end,origin+(j+length/2)*cell,6.48+(6-i)*cell,
                                length*cell-.055,.39,19.5,color,group,depth=.7,fade=.10 if snap else .31,opacity=.92)
                    j+=length
        origin+=width*cell
    if not snap:
        story.move(beat,group,1.5,(0,1.7,6),(0,-.18,-.44),(0,0,0))
    story.move(end-1.45,group,1.4,(0,0,0),(0,.22,.85),(0,1.3,4))


def claw(story,beat,group,color,side):
    for i in range(4):
        x=side*(8.8-i*1.16)
        y=8.9+i*.5
        a=(x,y)
        b=(x-side*2.0,y-3.1)
        c=(x-side*4.32,y-4.9)
        story.path(beat+i*.13,beat+2.85+i*.13,[a,b,c],15+i*.60,
                   color,group,thick=.41-i*.052,opacity=.95-.07*i,fade=.38,depart=-3)
    story.move(beat,group,2.9,(side*4,2,3),(0,0,0),(-side*2.0,-.3,-1))


def book_frame(story):
    group='cuento-marco'
    for z,col,k in [(16,AMBER,1),(24,VIOLET,1.45),(36,DARK,2.0)]:
        for side in (-1,1):
            points=mirror([(2.95*k,-.8),(7.4*k,-.4),(7.7*k,6.25*k),
                           (5.7*k,8.2*k),(1.25*k,8.2*k)],side)
            story.path(395,459,points,z,col,group,thick=.30*k,opacity=.82,depth=.70)
    story.move(395,group,4,(0,-3,8),(0,.2,-.4),(0,0,0))
    story.move(453,group,6,(0,0,0),(0,1.8,2),(0,7,9))


def clock(story):
    group='cuento-reloj'
    center=(-6.2,6.0)
    z=17
    def xy(a,r):
        return center[0]+sin(a)*r,center[1]+cos(a)*r
    outline=[xy(i*2*pi/24,2.15) for i in range(25)]
    story.path(402,430,outline,z,AMBER,group,thick=.24,opacity=.8)
    for i in range(12):
        angle=i*2*pi/12
        story.line(402+i*.16,430,xy(angle,1.78),xy(angle,2.0),z-.3,PALE,group,thick=.15,opacity=.74)
    for i in range(9):
        beat=403+i*2.7
        story.line(beat,min(beat+2.95,430),center,xy(i*pi/6,1.61),z-.5,AMBER,group,
                   thick=.24,opacity=.97,fade=.18)
    story.move(402,group,3.8,(-2.2,.3,5),(0,0,0),(0,0,0))


def drawing(story,beat,end,group,paths,z):
    for i,(points,color,width) in enumerate(paths):
        story.path(beat+i*.12,end,points,z-i*.008,color,group,thick=width,stagger=.12,fade=.48,opacity=.94)


def fairy_tale(story):
    book_frame(story)
    clock(story)
    # Keep the warrior's insignia below the overhead frame. The straight blade
    # and pointed shield are behind the note lane, separate from the rat reveal.
    shield=[
        ([(-2.87,8.15),(-.67,8.52),(1.54,8.15),(1.38,6.70),
          (.79,5.61),(-.67,4.62),(-2.13,5.61),(-2.72,6.70),(-2.87,8.15)],AMBER,.33),
        ([(-2.28,7.63),(-.67,7.89),(.94,7.63),(.82,6.87),
          (.39,6.03),(-.67,5.25),(-1.73,6.03),(-2.16,6.87),(-2.28,7.63)],CORAL,.20),
        ([(-1.43,6.98),(-.69,7.43),(.05,6.98),(-.69,6.50),(-1.43,6.98)],AMBER,.21),
    ]
    sword=[
        ([(1.20,6.00),(3.63,9.12),(4.36,9.43),(4.16,8.66),(1.88,5.52)],PALE,.29),
        ([(1.54,5.78),(3.95,8.98)],BLUE,.18),
        ([(.96,6.30),(2.21,5.35)],AMBER,.34),
        ([(1.45,5.79),(.62,4.68)],CORAL,.29),
        ([(.47,4.74),(.79,4.50)],AMBER,.27),
    ]
    for name,paths,z,side in (
        ('cuento-escudo',shield,20.0,-1),
        ('cuento-espada',sword,21.0,1),
    ):
        for points,color,width in paths:
            story.path(414,440.7,points,z,color,name,thick=width,fade=.39,
                       depth=.36,opacity=.92)
        story.move(414,name,2.4,(side*1.35,.2,3),(0,0,0),(0,0,0))
        story.move(438.2,name,2.5,(0,0,0),(side*.83,.14,.53),(side*3.1,.60,5))
    # Draw both halves at the same instant, on the same depth plane. Keep the
    # whole silhouette overhead, separate from the note lane and the page frame.
    beat,end,z=440.7,453.0,20.5
    group='cuento-rata'
    right=[
        ([(0,8.48),(.93,8.52),(1.70,8.28),(2.32,7.77),(2.60,7.13),
           (2.24,6.50),(1.55,6.10),(.72,5.67),(0,5.57)],MINT,.36),
        ([(1.70,8.28),(1.54,8.88),(1.76,9.43),(2.30,9.71),
           (2.88,9.64),(3.25,9.27),(3.34,8.65),(3.08,8.14),(2.56,7.93)],VIOLET,.36),
        ([(2.09,8.39),(1.98,8.78),(2.15,9.11),(2.52,9.23),
           (2.83,9.04),(2.85,8.66),(2.61,8.40)],CORAL,.17),
        ([(1.04,7.71),(1.34,7.60)],AMBER,.32),
        ([(.17,6.36),(.44,6.24),(.48,5.94),(.13,5.90),(.12,6.26)],PALE,.20),
    ]
    for side in (-1,1):
        for points,color,width in right:
            story.path(beat,end,mirror(points,side),z,color,group,thick=width,
                       fade=.28,depth=.36,opacity=.92)
    story.path(beat,end,[(-.40,6.82),(0,6.65),(.40,6.82),(-.40,6.82)],z-.07,
               CORAL,group,thick=.23,fade=.28,opacity=.91)
    story.move(beat,group,2.25,(0,0,3.8),(0,.04,-.31),(0,0,0))
    story.move(450.9,group,2.1,(0,0,0),(0,.35,1.8),(0,1.7,6.5))

    # The small cheese wedge supplies a second readable clue without attaching
    # unilateral lines to the face. The broken rim represents the missing bite.
    cheese='cuento-queso'
    story.path(445.1,453.0,[(3.75,5.28),(5.85,5.28),(5.85,6.75),(5.40,6.46),
               (5.16,6.50),(5.04,6.75),(3.75,5.28)],22,AMBER,cheese,thick=.23,fade=.31,opacity=.86)
    for x,y in [(4.64,5.58),(5.32,5.76)]:
        story.path(445.1,453.0,[(x-.13,y),(x,y+.14),(x+.15,y),(x,y-.14),(x-.13,y)],
                   21.9,CORAL,cheese,thick=.13,fade=.31,opacity=.82)
    story.move(445.1,cheese,1.8,(.5,-.35,4),(0,.10,0),(0,0,0))


def melodic_ribbon(story,beat,stop,group,color,index):
    # Five coherent light paths cross the roof, with related reflections below.
    for side in (-1,1):
        for band in range(5):
            z=13+band*4.3
            k=z/18
            phase=(index+band)*pi/5
            top=[(side*(2.5+i*1.51)*k,(7.05+band*.25+sin(phase+i*.80)*1.24-2.1)*k+2.1) for i in range(5)]
            floor=[(side*(3.25+i*1.45)*k,-.42+.45*sin(i*.80+phase)) for i in range(5)]
            story.path(beat+band*.26,stop,top,z,color if band%2==0 else VIOLET,group,
                       thick=.26*k,stagger=.10,opacity=.81-.06*band,depart=-3)
            story.path(beat+.6+band*.26,stop,floor,z,BLUE,group,thick=.21*k,
                       stagger=.10,opacity=.56-.045*band,depart=-3)
    story.move(beat,group,stop-beat,(0,-.65,6),(0,.53,0),(0,-.24,-1))


def charge(story,start,end):
    for i,(beat,spread) in enumerate(((587,1.4),(595,.95),(603,.55),(611,.15),(619,-.10),(627,-.35),(635,-.55),(643,-.75))):
        group=f'reja-compresion-{i}'
        for side in (-1,1):
            for tooth in range(7):
                x=side*(4.4+tooth*.68)
                y=1.9+tooth*.15
                story.line(beat+tooth*.22,min(end,beat+8.8),(x,-.4),(x+side*.5,y+5.25),
                           14+tooth*1.35,CORAL if tooth%2==0 else AMBER,group,
                           thick=.38,depth=.56,fade=.40,opacity=.87)
        story.move(beat,group,5.8,(0,3.6,11+spread),(0,1.25,1.2),(0,0,spread))


def special_tag(story,beat,i):
    group=f'firma-{i}'
    for j in range(3):
        for side in (-1,1):
            x=side*(6.78+j*.55)
            y=4.8+j*.9
            story.line(beat+j*.45,beat+2.6,(x,y),(x+side*2.2,y+.46),13.3+j*1.18,
                       VIOLET if j<2 else PALE,group,thick=.40,opacity=.88,fade=.28,depart=-2)


def fractured_ceiling(story):
    for side in (-1,1):
        for i in range(4):
            group=f'fractura-drop-{side}-{i}'
            beat=667+i*.37
            z=13+3.8*i
            k=z/17
            base=[(.68,9.3),(2.3,7.85),(4.1,8.48),(5.5,6.41),(8.2,5.15),(9.8,2.38)]
            rays=[(x*k,(y-2.1)*k+2.1) for x,y in base]
            shape=mirror(rays,side)
            color=MINT if i%2==0 else PALE
            story.path(beat,beat+4.4,shape,z,color,group,stagger=.069,thick=.51*k,
                       opacity=.94-.11*i,fade=.28,depth=.63,depart=-2)
            for k1,k2 in ((0,2),(1,3),(2,5)):
                story.line(beat+.35,beat+4.15,shape[k1],shape[k2],z+.34,VIOLET,group,
                           thick=.23*k,opacity=.70,fade=.32,depart=-2)
            story.move(beat,group,4.0,(-side*.65,-1.2,4),(side*.7,.43,-.1),(side*2.7,2.1,3))


def secret_weapon(story):
    count=3
    for ring in range(count):
        beat=747+1.68*ring
        z=21+ring*3
        group=f'onda-secreta-{ring}'
        k=z/21
        # The wave opens as a broad crescent across the upper view and spills
        # into the flanks, with a related reflection under the note corridor.
        profile=[(0,9.8),(2.1,9.22),(4.2,8.85),(6.1,7.55),(8.1,5.7),(9.7,3.8),(10.5,1.05)]
        for side in (-1,1):
            points=mirror([(x*k,(y-2.1)*k+2.1) for x,y in profile],side)
            story.path(beat,beat+5.25,points,z,PALE if ring==0 else MINT,group,
                       stagger=.14,thick=(.54-ring*.07)*k,opacity=.92-ring*.11,fade=.31,depart=-7)
            for i in range(3):
                x=side*(4.4+i*2.5)*k
                story.line(beat+.65+i*.23,beat+4.5,(x,-.4),(x+side*2.2,-.18),z,
                           BLUE,group,thick=.23,opacity=.68,fade=.42,depart=-7)
        story.move(beat,group,4.8,(0,1.7,5),(0,-.3,0),(0,1.8,-1.5))


def write_choreography(story):
    themes=[
        (3,75,'street','calle',(MINT,ROAD,DARK)),
        (75,139,'shutter','trampa',(CORAL,AMBER,(.34,.14,.21))),
        (139,247,'arena','primer-combate',(MINT,BLUE,(.13,.25,.34))),
        (247,299,'arena','segunda-ronda',(CORAL,VIOLET,(.32,.14,.29))),
        (299,331,'shutter','reten',(CORAL,AMBER,(.32,.13,.20))),
        (331,395,'arena','escape',(MINT,VIOLET,(.13,.27,.25))),
        (459,587,'choir','melodia',(BLUE,VIOLET,(.15,.22,.38))),
        (587,651,'shutter','carga',(CORAL,VIOLET,(.29,.13,.21))),
        (667,747,'arena','segundo-combate',(MINT,VIOLET,(.12,.28,.33))),
        (747,767,'choir','arma',(MINT,PALE,(.15,.25,.40))),
        (795,819,'shutter','ultimo-regreso',(CORAL,AMBER,(.27,.14,.25))),
        (819,859,'choir','ultimo-acorde',(VIOLET,MINT,(.16,.22,.38))),
    ]
    for start,end,style,group,palette in themes:
        # Chunks retain the same world layer while staying reasonably short-lived.
        for begin in range(start,end,24):
            room(story,begin,min(begin+25,end),group,palette,style)
        if group!='segundo-combate':
            story.move(start,group,3.2,(0,1.9,10),(0,-.12,-.55),(0,0,0))

    for i,(beat,backward) in enumerate(((8,False),(24.8,True),(46,False),(74.97,False),
                    (109,True),(683,False),(691,True),(708.8,False),(844,True))):
        travel_strip(story,beat,f'direccion-{i}',MINT if i not in (3,4) else CORAL,backward)
    for beat,end,group in ((36,56,'pasos-intro'),(697,709,'pasos-drop'),(810,839,'pasos-final')):
        footfalls(story,beat,end,group,(MINT,AMBER),step=2)

    for i,b in enumerate((90,91,92.125,*(93+.25*i for i in range(9)))):
        for side in (-1,1):
            x=side*(3.7+(i%6)*.73)
            story.line(b,b+.62,(x,.65),(x+side*.48,5.1-(i%3)*.65),13.1+i*.36,
                       AMBER if i%3==0 else CORAL,'dientes',thick=.46,opacity=.81,fade=.15,depart=-1)
    story.move(89.5,'trampa',6.9,(0,0,0),(0,-.35,-1.6),(0,1.6,4))
    story.move(105.4,'trampa',8,(0,1.6,4),(0,2.8,2),(0,0,0))
    story.move(130.9,'trampa',8.1,(0,0,0),(0,-.25,-2),(0,3.7,11))
    rush(story,139,4.6,'apertura-1',(MINT,VIOLET))

    for i,(beat,color,side) in enumerate(((166,MINT,-1),(203,VIOLET,1),(219,CORAL,-1),
                                          (291,AMBER,1),(315,CORAL,-1),(363,MINT,1),
                                          (677,MINT,-1),(701,VIOLET,1),(720,MINT,-1),(810,CORAL,1),
                                          (833,VIOLET,-1),(846,MINT,1))):
        claw(story,beat,f'zarpazo-{i}',color,side)
    for i,beat in enumerate((171.45,232.5,297.5,756.99)):
        special_tag(story,beat,i)

    sign(story,'ROUND 2',251.07,261.95,'anuncio-ronda',AMBER)
    sign(story,'FIGHT!',262.5,266.4,'anuncio-combate',PALE,snap=True)
    rush(story,266.97,4.5,'apertura-ronda',(CORAL,AMBER))
    story.move(313.5,'reten',7,(0,0,0),(.9,-.42,-.8),(0,-2.8,6))
    story.move(386,'escape',8.9,(0,0,0),(0,1,1),(0,3,13))
    fairy_tale(story)

    for i,(beat,end) in enumerate(((459,483),(483,515),(515,547),(547,571),(571,587),
                                    (819,843),(843,863.25))):
        melodic_ribbon(story,beat,end,f'cinta-{i}',(BLUE,MINT,PALE,VIOLET)[i%4],i)
    charge(story,587,651)
    rush(story,651,5.1,'subida-final',(CORAL,VIOLET),'in')
    rush(story,658,3,'contraccion',(VIOLET,CORAL),'in')
    fractured_ceiling(story)
    story.move(667,'segundo-combate',5.9,(0,-1,5),(0,.85,-2.2),(0,0,0))
    rush(story,687,3.7,'frase-frente-fondo',(VIOLET,MINT))
    rush(story,710,4.5,'respuesta-estribillo',(MINT,BLUE),'in')
    secret_weapon(story)
    rush(story,795,4.9,'reentrada',(CORAL,AMBER),'in')
    rush(story,827,4.65,'respuesta-final',(VIOLET,MINT),'in')
    rush(story,858.99,4.3,'cierre',(MINT,BLUE),'in')
    for i in range(3):
        for side in (-1,1):
            z=13+i*5
            story.line(862+i*.34,867.625,(side*(3.6+i*.82),.12),(side*(9+i*1.2),3.7),z,
                       VIOLET if i%2 else MINT,'estela',thick=.33,opacity=.70,fade=1.27,depart=3)
    story.animate(0,GLOBAL,0,dissolve=[[1,0]])
    story.animate(766.25,GLOBAL,.75,dissolve=[[1,0],[0,1]])
    story.animate(795,GLOBAL,.28,dissolve=[[0,0],[1,1]])


def response_to_audio(story, path):
    with path.open(encoding='utf-8-sig') as file:
        cues=json.load(file)['cues']
    sections=[
        (8,75,'calle'),(76,138,'trampa'),(140,247,'primer-combate'),
        (271,298,'segunda-ronda'),(301,330,'reten'),(332,387,'escape'),
        (462,586,'melodia'),(588,647,'carga'),(670,746,'segundo-combate'),
        (749,765,'arma'),(797,818,'ultimo-regreso'),(822,855,'ultimo-acorde'),
    ]
    for lo,hi,group in sections:
        # Whole facades breathe with combined attacks. Smaller transient sparks would
        # compete with the action already assigned to the lyric.
        selected=[c for c in cues if lo<=c['beats']<hi and c['class']=='hit']
        last=lo-4
        for cue in selected:
            beat=cue['beats']
            if beat-last<3:
                continue
            story.pulse(beat,group,1.45,high=.99,low=.76)
            last=beat


DROP_RANGES=((139,395),(667,767),(795,859))
BASS_PLATE_PREFIX='placa-grave-'


def bass_drop_panels(story, analysis_path, notes):
    from bisect import bisect_left

    accents=read(analysis_path)['transitorios']
    note_beats=sorted({n['b'] for n in notes})
    accents=[(e['beat_mapa'],e['intensidades'].get('grave',0)) for e in accents]
    key_hits={139,219,267,291,315,363,667,700,747}
    selected=[]
    for lo,hi in DROP_RANGES:
        candidates={round(b,3): weight for b,weight in accents
                    if lo<=b<hi-.2 and weight>=.70}
        for beat in key_hits:
            if lo<=beat<hi:
                candidates[beat]=max(1.59,candidates.get(beat,0))
        beats=[]
        for beat,weight in sorted(candidates.items(),key=lambda cue:-cue[1]):
            index=bisect_left(note_beats,beat)
            nearby=note_beats[max(0,index-1):index+1]
            if not any(abs(beat-n)<=2.5 for n in nearby):
                continue
            if any(abs(beat-chosen)<.62 for chosen,_ in beats):
                continue
            beats.append((beat,weight))
        selected.extend((beat,weight,lo,hi) for beat,weight in sorted(beats))

    for index,(beat,weight,lo,hi) in enumerate(selected):
        strong=weight>=1.36
        side=(-1,1)[index%2]
        travel=1.42 if strong else 1.11
        earliest=795 if lo==795 else lo-travel
        start=round(max(earliest,beat-travel),3)
        if beat-start<.22:
            continue
        stop=round(min(beat+(.77 if strong else .57),hi),3)
        anim_length=round(stop-start,3)
        landing=round((beat-start)/anim_length,7)
        bounce=round((beat-start+.13)/anim_length,7)
        return_to_floor=round(min(1,(beat-start+.29)/anim_length),7)
        group=f'{BASS_PLATE_PREFIX}{beat:.3f}'
        color=MINT if lo==667 or beat<219 else CORAL
        if lo==667 and beat>=747:
            color=PALE
        for direction in (-1,1) if strong else (side,):
            story.plane(start,stop,direction*(3.28 if strong else 3.12),-.35,
                        1.34 if strong else .97,2.25 if strong else 1.63,
                        10.2 if strong else 11.4,color,group,
                        depth=.74 if strong else .54,opacity=.93 if strong else .81,fade=.13)
        story.animate(start,group,anim_length,offsetPosition=[
            [0,5.1 if strong else 4.65,0,0],
            [0,0,0,landing,'easeInQuad'],
            [0,.16 if strong else .09,0,bounce,'easeOutQuad'],
            [0,0,0,return_to_floor,'easeInQuad'],
            [0,0,0,1],
        ])


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf-8')


def build(source, first_cut, destination):
    if destination.exists():
        raise FileExistsError(destination)
    original=read(source/MAP)
    chart=deepcopy(original)
    info=read(first_cut/'Info.dat')
    assert info['_beatsPerMinute']==360 and not chart['bpmEvents'] and not info['_songTimeOffset']
    if any(WIP_START<n['b']<WIP_END for n in chart['colorNotes']):
        raise ValueError('The reserved interval has since been mapped.')
    story=Story()
    write_choreography(story)
    response_to_audio(story,first_cut/'wall-design'/'audio-cues.json')
    bass_drop_panels(story,source/'acentos-para-muros.json',chart['colorNotes'])
    data=chart.setdefault('customData',{})
    data['fakeObstacles']=sorted(data.get('fakeObstacles',[])+story.walls,key=lambda w:w['b'])
    data['customEvents']=sorted(data.get('customEvents',[])+story.events,key=lambda e:e['b'])
    used={t for w in story.walls for t in w['customData']['track']}
    assert all(e['d']['track'] in used for e in story.events)
    assert all(w['customData']['uninteractable'] for w in story.walls)
    assert all(w['b']>=WIP_END or w['b']+w['d']<=WIP_START+1e-8 for w in story.walls)
    assert all(v==chart[k] for k,v in original.items() if k!='customData')
    assert all(v==data[k] for k,v in original['customData'].items())
    info['_songSubName']='La ciudad de Glacine · Versión narrativa'
    info['_difficultyBeatmapSets'][0]['_difficultyBeatmaps'][0]['_customData']['_difficultyLabel']='Tekkk + Glacine · Versión narrativa'
    with tempfile.TemporaryDirectory(prefix='rat-narrative-',dir=destination.parent) as temp:
        staging=Path(temp)/'level'
        staging.mkdir()
        for filename in (info['_songFilename'],info['_coverImageFilename'],'BPMInfo.dat','IMG_6085.jpg'):
            shutil.copyfile(source/filename,staging/filename)
        write(staging/MAP,chart)
        write(staging/'Info.dat',info)
        scripts=staging/'wall-design'
        scripts.mkdir()
        shutil.copyfile(Path(__file__),scripts/'build_rat_story.py')
        shutil.copyfile(first_cut/'wall-design'/'audio-cues.json',scripts/'audio-cues.json')
        staging.rename(destination)
    print(f'{len(story.walls)} walls, {len(story.events)} custom events, {len(used)-1} named scenery groups')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('first_cut',type=Path)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    build(args.source,args.first_cut,args.destination)
