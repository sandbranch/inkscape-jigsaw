#!/usr/bin/env python3
'''
Copyright (C) 2011 Mark Schafer <neon.mark (a) gmail dot com>

This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; either version 2 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, write to the Free Software
Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  USA
'''

# Build a Jigsaw puzzle for Lasercutting.
# User defines:
# - dimensions,
# - number of pieces in X and Y,
# - notch size,
# - random amount of perturbation for uniqueness,
# - border and rounding for border and inner corners
# - random or random seed for repeats

### 0.1 make basic jigsaw for lasercut - March 2011
### 0.2 add random seed so repeatable, add pieces for manual booleans - May 2011
### 0.3 add some no-knob edges - June 2019
### 0.4 Inkscape 1.x fixes; colours, piece size, separated pieces (from MightyScape) - 2026

### Todo
# add option to cut pieces:
#    - taking two rows(cols) at a time - reverse the second one and concat on end - add z to close
#    - taking a row and a col - do intersect = piece.

__version__ = "0.4"

import inkex
import sys, math, random, copy, re
from lxml import etree
from inkex.paths import Path, CubicSuperPath

def dirtyFormat(path):
    return str(path).replace('[','').replace(']','').replace(',','').replace('\'','')
          
def randomize(x_y, radius, norm=True, absolute=False):
    """ return x,y moved by a random amount inside a radius.
        use uniform distribution unless
         - norm = True - then use a normal distribution
        If absolute is true - ensure random is only added to x,y  """
    # if norm:
        # r = abs(random.normalvariate(0.0,0.5*radius))
    # else:
        # r = random.uniform(0.0,radius)
    x, y = x_y
    a = random.uniform(0.0,2*math.pi)
    x += math.cos(a)*radius
    y += math.sin(a)*radius
    if absolute:
        x = abs(x)
        y = abs(y)
    return [x, y]

def add_rounded_rectangle(startx, starty, radius, width, height, style, name, parent, mask=False):
    line_path = [['M', [startx, starty+radius]]]
    if radius > 0.0: # rounded corners
        line_path.append(['c', [0, -radius/2, radius/2, -radius, radius, -radius]])
        if mask == "Below":
               line_path.append(['m', [width-2*radius, 0,]])
        else:
            line_path.append(['c', [radius/2, 0, width-2*radius-radius/2, 0, width-2*radius,0 ]]) # top line
        line_path.append(['c', [radius/2, 0, radius, radius/2, radius, radius]])
        line_path.append(['c', [0, radius/2, 0, height-2*radius-radius/2, 0, height-2*radius]]) # RHS line
        line_path.append(['c', [0, radius/2, -radius/2, radius, -radius, radius]])
        line_path.append(['c', [-radius/2,0, -width+2*radius+radius/2,0, -width+2*radius,0]]) # bottom line
        line_path.append(['c', [-radius/2, 0, -radius, -radius/2, -radius, -radius]])
        if mask == "Right":
            line_path.append(['m', [0, height]])
        else:
            line_path.append(['c', [0, -radius/2, 0, -height+2*radius+radius/2, 0, -height+2*radius]]) # LHS line
    else: # square corners
        if mask == "Below":
            line_path.append(['m', [width, 0]])
            line_path.append(['l', [0, height, -width, 0, 0, -height]])
        elif mask == "Right":
            line_path.append(['l', [width, 0, 0, height, -width, 0,]])
        else: # separate
            line_path.append(['l', [width, 0, 0, height, -width, 0, 0, -height]])
    #
    #sys.stderr.write("%s\n"% line_path)
    attribs = {'style':str(inkex.Style(style)), inkex.addNS('label','inkscape'):name, 'd':dirtyFormat(line_path)}
    #sys.stderr.write("%s\n"% attribs)
    etree.SubElement(parent, inkex.addNS('path','svg'), attribs )

###----------------------
### all for intersection  from http://www.kevlindev.com/gui/index.htm

def get_derivative(polynomial):
    deriv = []
    for i in range(len(polynomial)):
        deriv.append(i* polynomial[i])
    return deriv

class LasercutJigsaw(inkex.Effect):

    def __init__(self):
        inkex.Effect.__init__(self)
        self.arg_parser.add_argument("-x", "--width", type=float, default=50.0, help="The Box Width - in the X dimension")
        self.arg_parser.add_argument("-y", "--height", type=float, default=30.0, help="The Box Height - in the Y dimension")
        self.arg_parser.add_argument("-u", "--units", type=str, default="cm", help="The unit of the box dimensions")
        self.arg_parser.add_argument("-w", "--pieces_W", type=int, default=11, help="How many pieces across")
        self.arg_parser.add_argument("-z", "--pieces_H", type=int, default=11, help="How many pieces down")
        self.arg_parser.add_argument("-k", "--notch_percent", type=float, default=0.0, help="Notch relative size. 0 to 1. 0.15 is good")
        self.arg_parser.add_argument("-r", "--rand", type=float, default=0.1, help="Amount to perturb the basic piece grid.")
        self.arg_parser.add_argument("-i", "--innerradius", type=float, default=5.0, help="0 implies square corners")
        self.arg_parser.add_argument("-b", "--border", type=inkex.Boolean, default=False, help="Add Outer Surround")
        self.arg_parser.add_argument("-a", "--borderwidth", type=float, default=10.0, help="Size of external surrounding border.")
        self.arg_parser.add_argument("-o", "--outerradius", type=float, default=5.0, help="0 implies square corners")
        self.arg_parser.add_argument("-p", "--pack", type=str, default="Below", help="Where to place backing piece on page")
        self.arg_parser.add_argument("-g", "--use_seed", type=inkex.Boolean, default=False, help="Use the kerf value as the drawn line width")
        self.arg_parser.add_argument("-s", "--seed", type=int, default=12345, help="Random seed for repeatability")
        self.arg_parser.add_argument("-j", "--pieces", type=inkex.Boolean, default=False, help="Create separated pieces")
        self.arg_parser.add_argument("--shift", type=float, default=0.0, help="Spread the separated pieces apart by this %% of a piece")
        self.arg_parser.add_argument("--sizetype", default="boxsize", help="Width and height are of the whole jigsaw (boxsize) or of one piece (partsize)")
        self.arg_parser.add_argument("--color_border", type=inkex.Color, default=inkex.Color("#0000ff"), help="Border and pieces colour")
        self.arg_parser.add_argument("--color_jigsaw", type=inkex.Color, default=inkex.Color("#0000ff"), help="Jigsaw lines colour")
        self.arg_parser.add_argument("-n", "--smooth_edges", type=inkex.Boolean, default=False, help="Allow pieces with smooth edges.")
        self.arg_parser.add_argument("-f", "--noknob_frequency", type=float, default=10, help="Percentage of smooth-sided edges.")                              
        # dummy for the doc tab - which is named
        self.arg_parser.add_argument("--tab", default="use", help="The selected UI-tab when OK was pressed")

    def add_jigsaw_horiz_line(self, startx, starty, stepx, steps, width, style, name, parent):
        """ complex version All C smooth
            - get ctrl pt offset and use on both sides of each node (negate for smooth)"""
        line_path = []
        # starts with an M - then C with first point same as M = smooth (also last point still in C but doubled)
        line_path.append(['M', [startx, starty]])
        clist = [startx, starty] # duplicate 1st point so its smooth
        for i in range(1,steps+1):
            flip = 1
            if random.uniform(0.0,1.0) < 0.5:
                flip = -1
            do_smooth = False
            if self.smooth_edges:
                if random.uniform(0.0,100.0) < self.noknob_frequency:
                    do_smooth = True
            if do_smooth:
                pt1 = randomize((startx+i*stepx/2+stepx/2*(i-1), starty), self.random_radius/3, True)
                rand1 = randomize((0, 0), self.random_radius/4, True, True)
                # up to pt1
                ctrl1 = (-self.notch_step*1.5, self.notch_step*1.5)
                clist.extend([pt1[0]+ctrl1[0]-rand1[0], pt1[1]-ctrl1[1]*flip+rand1[1]*flip])
                clist.extend(pt1)
                # last ctrl point for next step
                clist.extend([pt1[0]-ctrl1[0]+rand1[0], pt1[1]+ctrl1[1]*flip-rand1[1]*flip])
            else:
                pt1 = randomize((startx-self.notch_step+i*stepx/2+stepx/2*(i-1), starty+self.notch_step/4*flip), self.random_radius/3, True)
                pt2 = randomize((startx-self.notch_step+i*stepx/2+stepx/2*(i-1), starty-self.notch_step*flip), self.random_radius/3, True)
                # pt3 is foor tip of the notch - required ?
                pt4 = randomize((startx+self.notch_step+i*stepx/2+stepx/2*(i-1), starty-self.notch_step*flip), self.random_radius/3, True) #mirror of 2
                pt5 = randomize((startx+self.notch_step+i*stepx/2+stepx/2*(i-1), starty+self.notch_step/4*flip), self.random_radius/3, True) # mirror of pt1
                # Create random local value for x,y of handle - then reflect to enforce smoothness
                rand1 = randomize((0, 0), self.random_radius/4, True, True)
                rand2 = randomize((0, 0), self.random_radius/4, True, True)
                rand4 = randomize((0, 0), self.random_radius/4, True, True)
                rand5 = randomize((0, 0), self.random_radius/4, True, True)
                # up to pt1
                #ctrl1_2 = (startx+i*stepx/2+(i-1)*stepx/2, starty-self.notch_step/3)
                ctrl1 = (self.notch_step/1.2, -self.notch_step/3)
                clist.extend([pt1[0]-ctrl1[0]-rand1[0], pt1[1]-ctrl1[1]*flip+rand1[1]*flip])
                clist.extend(pt1)
                # up to pt2
                clist.extend([pt1[0]+ctrl1[0]+rand1[0], pt1[1]+ctrl1[1]*flip-rand1[1]*flip])
                ctrl2 = (0, -self.notch_step/1.2)
                clist.extend([pt2[0]+ctrl2[0]-rand2[0], pt2[1]-ctrl2[1]*flip+rand2[1]*flip])
                clist.extend(pt2)
                # up to pt4
                clist.extend([pt2[0]-ctrl2[0]+rand2[0], pt2[1]+ctrl2[1]*flip-rand2[1]*flip])
                ctrl4 = (0, self.notch_step/1.2)
                clist.extend([pt4[0]+ctrl4[0]-rand4[0], pt4[1]-ctrl4[1]*flip+rand4[1]*flip])
                clist.extend(pt4)
                # up to pt5
                clist.extend([pt4[0]-ctrl4[0]+rand4[0], pt4[1]+ctrl4[1]*flip-rand4[1]*flip])
                ctrl5 = (self.notch_step/1.2, self.notch_step/3)
                clist.extend([pt5[0]-ctrl5[0]+rand5[0], pt5[1]-ctrl5[1]*flip-rand5[1]*flip])
                clist.extend(pt5)
                # last ctrl point for next step
                clist.extend([pt5[0]+ctrl5[0]-rand5[0], pt5[1]+ctrl5[1]*flip+rand5[1]*flip])        
        #
        clist.extend([width, starty, width, starty]) # doubled up at end for smooth curve
        line_path.append(['C',clist])
        line_style = str(inkex.Style(style))
        attribs = { 'style':line_style, 'id':name, 'd':dirtyFormat(line_path)}
        etree.SubElement(parent, inkex.addNS('path','svg'), attribs )

    def create_horiz_blocks(self, group, gridy, style, width=None, height=None):
        """ Closed row pieces between consecutive lines of gridy.
            width and height default to the jigsaw size; the column
            pieces pass them swapped because the column lines are drawn
            as horizontal lines and rotated into place afterwards. """
        if width is None:
            width, height = self.width, self.height
        path = lastpath = 0
        blocks = []
        count = 0
        for node in gridy.iterchildren():
            if node.tag == inkex.addNS('path','svg'): # which they ALL should because we just made them
                path = CubicSuperPath(node.get('d')) # turn it into a global C style SVG path
                #sys.stderr.write("count: %d\n"% count)
                if count == 0: # first one so use the top border
                    spath = node.get('d') # work on string instead of cubicpath
                    lastpoint = spath.split()[-2:]
                    lastx = float(lastpoint[0])
                    lasty = float(lastpoint[1])
                    #sys.stderr.write("lastpoint: %s\n"% lastpoint)
                    spath += ' %f %f %f %f %f %f' % (lastx,lasty-self.inner_radius, lastx,1.5*self.inner_radius, lastx,self.inner_radius)
                    spath += ' %f %f %f %f %f %f' % (width,self.inner_radius/2, width-self.inner_radius/2,0, width-self.inner_radius,0)
                    spath += ' %f %f %f %f %f %f' % (width-self.inner_radius/2,0, 1.5*self.inner_radius,0, self.inner_radius, 0)
                    spath += ' %f %f %f %f %f %f' % (self.inner_radius/2, 0, 0,self.inner_radius/2, 0,self.inner_radius)
                    spath += 'z'
                    #sys.stderr.write("spath: %s\n"% spath)
                    #
                    name = "RowPieces_%d" % (count)
                    attribs = { 'style':style, 'id':name, 'd':spath }
                    n = etree.SubElement(group, inkex.addNS('path','svg'), attribs )
                    blocks.append(n) # for direct traversal later
                else: # internal line - concat a reversed version with the last one
                    thispath = copy.deepcopy(path)
                    for i in range(len(thispath[0])): # reverse the internal C pairs
                        thispath[0][i].reverse()
                    thispath[0].reverse() # reverse the entire line
                    lastpath[0].extend(thispath[0]) # append
                    name = "RowPieces_%d" % (count)
                    attribs = { 'style':style, 'id':name, 'd':dirtyFormat(lastpath) }
                    n = etree.SubElement(group, inkex.addNS('path','svg'), attribs )
                    blocks.append(n) # for direct traversal later
                    n.set('d', n.get('d')+'z') # close it
                #
                count += 1
                lastpath = path
        # do the last row
        spath = node.get('d') # work on string instead of cubicpath
        lastpoint = spath.split()[-2:]
        lastx = float(lastpoint[0])
        lasty = float(lastpoint[1])
        #sys.stderr.write("lastpoint: %s\n"% lastpoint)
        spath += ' %f %f %f %f %f %f' % (lastx,lasty+self.inner_radius, lastx,height-1.5*self.inner_radius, lastx,height-self.inner_radius)
        spath += ' %f %f %f %f %f %f' % (width,height-self.inner_radius/2, width-self.inner_radius/2,height, width-self.inner_radius,height)
        spath += ' %f %f %f %f %f %f' % (width-self.inner_radius/2,height, 1.5*self.inner_radius,height, self.inner_radius, height)
        spath += ' %f %f %f %f %f %f' % (self.inner_radius/2, height, 0,height-self.inner_radius/2, 0,height-self.inner_radius)
        spath += 'z'
        #
        name = "RowPieces_%d" % (count)
        attribs = { 'style':style, 'id':name, 'd':spath }
        n = etree.SubElement(group, inkex.addNS('path','svg'), attribs )
        blocks.append(n) # for direct traversal later
        #
        return(blocks)
    

    def create_pieces(self, jigsaw, gridx, gridy):
        """ Make one closed path per jigsaw piece.

            Row strips (between consecutive horizontal lines) and column
            strips (between consecutive vertical lines) are built first;
            each piece is the intersection of one row strip and one column
            strip, done by Inkscape's path-intersection (Path > Intersection)
            in a background Inkscape run. If Inkscape cannot be run, the
            strips are left one jigsaw width to the right for manual
            boolean operations, as older versions did. """
        g_attribs = {inkex.addNS('label','inkscape'):'JigsawPieces:X' + \
                     str( self.pieces_W )+':Y'+str( self.pieces_H ) }
        jigsaw_pieces = etree.SubElement(jigsaw, 'g', g_attribs)
        line_style = str(inkex.Style(self.border_style))
        #
        xblocks = self.create_horiz_blocks(jigsaw_pieces, gridy, line_style)
        # The column lines (gridx) are horizontal lines rotated into place
        # by their transform, so build the column pieces in that frame
        # (width and height swapped) and rotate them the same way.
        yblocks = self.create_horiz_blocks(jigsaw_pieces, gridx, line_style,
                                           self.height, self.width)
        for node in yblocks:
            node.set('id', node.get('id').replace('RowPieces', 'ColPieces'))
            node.set('transform', 'translate(%f,%f) rotate(90)' % (self.width, 0))
            node.apply_transform()
        # top to bottom, left to right
        xblocks.sort(key=lambda n: n.bounding_box().top)
        yblocks.sort(key=lambda n: n.bounding_box().left)

        pieces = self.intersect_strips(xblocks, yblocks)
        if pieces is None:
            # no Inkscape to run: leave the strips beside the jigsaw
            for node in xblocks + yblocks:
                node.set('transform', 'translate(%f,%f)' % (self.width, 0))
                node.apply_transform()
            return False

        for node in xblocks + yblocks:
            node.delete()
        # spread the pieces apart around the centre by shift % of a piece
        dx = self.options.shift / 100.0 * self.width / self.pieces_W
        dy = self.options.shift / 100.0 * self.height / self.pieces_H
        for (row, col), d in sorted(pieces.items()):
            name = 'Piece_%d_%d' % (row + 1, col + 1)
            path = inkex.PathElement()
            path.set('d', d)
            path.set('style', line_style)
            path.set('id', self.svg.get_unique_id(name + '_'))
            path.label = name
            if dx or dy:
                path.path = path.path.translate((col - (self.pieces_W - 1) / 2.0) * dx,
                                                (row - (self.pieces_H - 1) / 2.0) * dy)
            jigsaw_pieces.append(path)
        return True

    def intersect_strips(self, rows, cols):
        """ Intersect every row strip with every column strip in a
            background Inkscape run. Returns {(row, col): d} or None when
            Inkscape is not available or failed. """
        from inkex.command import inkscape_command, CommandNotFound, ProgramRunError
        root = etree.Element(inkex.addNS('svg', 'svg'), nsmap={None: inkex.NSS['svg']})
        actions = []
        for r, row in enumerate(rows):
            for c, col in enumerate(cols):
                a, b = 'r%dc%da' % (r, c), 'r%dc%db' % (r, c)
                etree.SubElement(root, inkex.addNS('path', 'svg'), {'id': a, 'd': row.get('d')})
                etree.SubElement(root, inkex.addNS('path', 'svg'), {'id': b, 'd': col.get('d')})
                actions.append('select-by-id:%s,%s;path-intersection;select-clear' % (a, b))
        try:
            out = inkscape_command(etree.tostring(root), actions=';'.join(actions))
        except (CommandNotFound, ProgramRunError, OSError) as err:
            self.msg("Could not run Inkscape to separate the pieces (%s); "
                     "the row and column strips are placed to the right of "
                     "the jigsaw for Path > Intersection by hand." % err)
            return None
        result = etree.fromstring(out if isinstance(out, bytes) else out.encode())
        pieces = {}
        for node in result.iter(inkex.addNS('path', 'svg')):
            m = re.match(r'r(\d+)c(\d+)a$', node.get('id') or '')
            if m and node.get('d'):
                pieces[(int(m.group(1)), int(m.group(2)))] = node.get('d')
        if len(pieces) != len(rows) * len(cols):
            self.msg("Inkscape returned %d of %d pieces; the row and column strips "
                     "are placed to the right of the jigsaw instead."
                     % (len(pieces), len(rows) * len(cols)))
            return None
        return pieces

    ###--------------------------------------------
    ### The main function called by the Inkscape UI
    def effect(self):
        # page in user units (for centering)
        page = self.svg.get_page_bbox()
        # extract fields from UI. viewport_to_unit honours the viewBox,
        # svg.unittouu does not, so documents with a scaled viewBox came
        # out the wrong size and off the page.
        units = self.options.units
        to_uu = lambda value: self.svg.viewport_to_unit("%r%s" % (value, units))
        self.width  = to_uu(self.options.width)
        self.height = to_uu(self.options.height)
        def line_style(color):
            return {'stroke': str(color.to_rgb()),
                    'stroke-opacity': '%g' % color.alpha,
                    'fill': 'none',
                    'stroke-width': self.svg.viewport_to_unit("0.1mm"),
                    'stroke-linecap': 'butt',
                    'stroke-linejoin': 'miter'}
        self.border_style = line_style(self.options.color_border)
        self.line_style = line_style(self.options.color_jigsaw)
        self.pieces_W = self.options.pieces_W
        self.pieces_H = self.options.pieces_H
        if self.options.sizetype == "partsize":
            # width and height are of one piece
            self.width *= self.pieces_W
            self.height *= self.pieces_H
        average_block = (self.width/self.pieces_W + self.height/self.pieces_H) / 2
        self.notch_step = average_block * self.options.notch_percent / 3 # 3 = a useful notch size factor
        self.smooth_edges = self.options.smooth_edges
        self.noknob_frequency = self.options.noknob_frequency          
        self.random_radius = self.options.rand * average_block / 5 # 5 = a useful range factor
        self.inner_radius = to_uu(self.options.innerradius)
        if self.options.innerradius < 0.01: self.inner_radius = 0.0 # snap to 0 for UI error when setting spinner to 0.0
        self.border = self.options.border
        self.borderwidth = to_uu(self.options.borderwidth)
        self.outer_radius = to_uu(self.options.outerradius)
        if self.options.outerradius < 0.01: self.outer_radius = 0.0 # snap to 0 for UI error when setting spinner to 0.0
        self.pack = self.options.pack
        # pieces
        self.pieces = self.options.pieces
        # random function
        if not self.options.use_seed:
            random.seed(self.options.seed)
        
        #
        # set up the main object in the current layer - group gridlines
        g_attribs = {inkex.addNS('label','inkscape'):'Jigsaw:X%d:Y%d (%d pieces)' % (
                     self.pieces_W, self.pieces_H, self.pieces_W * self.pieces_H)}
        layer = self.svg.get_current_layer()
        jigsaw_group = etree.SubElement(layer, 'g', g_attribs)
        #Group for X grid
        g_attribs = {inkex.addNS('label','inkscape'):'X_Gridlines'}
        gridx = etree.SubElement(jigsaw_group, 'g', g_attribs)
        #Group for Y grid
        g_attribs = {inkex.addNS('label','inkscape'):'Y_Gridlines'}
        gridy = etree.SubElement(jigsaw_group, 'g', g_attribs)

        # Draw the Border
        add_rounded_rectangle(0,0, self.inner_radius, self.width, self.height, self.border_style, 'innerborder', jigsaw_group)
        # Do the Border
        if self.border:
            add_rounded_rectangle(-self.borderwidth,-self.borderwidth, self.outer_radius, self.borderwidth*2+self.width,
                                  self.borderwidth*2+self.height, self.border_style, 'outerborder', jigsaw_group)
            # make a second copy below the jigsaw for the cutout BG
            if self.pack == "Below":
                add_rounded_rectangle(-self.borderwidth,self.borderwidth+ self.height, self.outer_radius, self.borderwidth*2+self.width,
                                      self.borderwidth*2+self.height, self.border_style, 'BG', jigsaw_group, self.pack)
            elif self.pack == "Right":
                add_rounded_rectangle(self.width+self.borderwidth,-self.borderwidth, self.outer_radius, self.borderwidth*2+self.width,
                                      self.borderwidth*2+self.height, self.border_style, 'BG', jigsaw_group, self.pack)
            else: # Separate
                add_rounded_rectangle(self.width+self.borderwidth*2,-self.borderwidth, self.outer_radius, self.borderwidth*2+self.width,
                                      self.borderwidth*2+self.height, self.border_style, 'BG', jigsaw_group)

        # Step through the Grid
        Xstep = self.width / (self.pieces_W)
        Ystep = self.height / (self.pieces_H)
        # Draw Horizontal lines on Y step with Xstep notches
        for i in range(1, self.pieces_H):
            self.add_jigsaw_horiz_line(0, Ystep*i, Xstep, self.pieces_W, self.width, self.line_style, 'YDiv'+str(i), gridy)
        # Draw Vertical lines on X step with Ystep notches
        for i in range(1, self.pieces_W):
            self.add_jigsaw_horiz_line(0, Xstep*i, Ystep, self.pieces_H, self.height, self.line_style, 'XDiv'+str(i), gridx)
            # Rotate lines into pos
            # actualy transform can have multiple transforms in it e.g. 'translate(10,10) rotate(10)'
        for node in gridx.iterchildren():
            if node.tag == inkex.addNS('path','svg'):
                node.set('transform', 'translate(%f,%f) rotate(90)' % (self.width, 0))
        # center the jigsaw
        center = inkex.Transform(translate=(page.left + (page.width - self.width) / 2,
                                            page.top + (page.height - self.height) / 2))
        if isinstance(layer, inkex.ShapeElement) and layer is not self.svg:
            # undo the layer's own transform so the jigsaw lands on the page
            center = -layer.composed_transform() @ center
        jigsaw_group.set('transform', str(center))
        
        # pieces
        if self.pieces:
            if self.create_pieces(jigsaw_group, gridx, gridy):
                # the separated pieces replace the lines and the inner border
                gridx.delete()
                gridy.delete()
                for node in jigsaw_group.xpath('./*[@inkscape:label="innerborder"]'):
                    node.delete()
       
if __name__ == '__main__':
	e = LasercutJigsaw()
	e.run()
