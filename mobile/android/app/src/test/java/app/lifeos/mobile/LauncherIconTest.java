package app.lifeos.mobile;

import org.junit.Test;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;
import org.w3c.dom.NodeList;

import javax.xml.parsers.DocumentBuilderFactory;
import java.io.File;
import java.util.ArrayList;
import java.util.List;

import static org.junit.Assert.assertEquals;

public final class LauncherIconTest {
    private static final String ANDROID_NS = "http://schemas.android.com/apk/res/android";
    private static final String RES = "src/main/res/";

    @Test
    public void adaptiveIconUsesTheLifeCoordinatesDesign() throws Exception {
        Document icon = readXml(RES + "mipmap-anydpi-v26/ic_lifeos.xml");
        Element root = icon.getDocumentElement();

        assertEquals("adaptive-icon", root.getTagName());
        assertEquals("@color/lifeos_launcher_background",
                root.getElementsByTagName("background").item(0).getAttributes()
                        .getNamedItemNS(ANDROID_NS, "drawable").getNodeValue());
        assertEquals("@drawable/ic_lifeos_foreground",
                root.getElementsByTagName("foreground").item(0).getAttributes()
                        .getNamedItemNS(ANDROID_NS, "drawable").getNodeValue());
        assertEquals("@drawable/ic_lifeos_monochrome",
                root.getElementsByTagName("monochrome").item(0).getAttributes()
                        .getNamedItemNS(ANDROID_NS, "drawable").getNodeValue());

        assertEquals("#26282A", launcherBackgroundColor());
        assertArtwork(readXml(RES + "drawable/ic_lifeos_foreground.xml"), "#F7F4EB", "#83B5A6");
        assertLegacyArtwork(readXml(RES + "mipmap/ic_lifeos.xml"), "#F7F4EB", "#83B5A6");
        assertArtwork(readXml(RES + "drawable/ic_lifeos_monochrome.xml"), "#FFFFFF", "#FFFFFF");
    }

    private static String launcherBackgroundColor() throws Exception {
        Document colors = readXml(RES + "values/colors.xml");
        return colors.getElementsByTagName("color").item(0).getTextContent().trim();
    }

    private static void assertArtwork(Document vector, String frameColor, String targetColor) {
        List<Element> paths = elements(vector.getElementsByTagName("path"));
        assertEquals(2, paths.size());
        assertMarkPaths(paths, 0, frameColor, targetColor);
    }

    private static void assertLegacyArtwork(Document vector, String frameColor, String targetColor) {
        List<Element> paths = elements(vector.getElementsByTagName("path"));
        assertEquals(3, paths.size());
        assertEquals("#26282A", paths.get(0).getAttributeNS(ANDROID_NS, "fillColor"));
        assertMarkPaths(paths, 1, frameColor, targetColor);
    }

    private static void assertMarkPaths(
            List<Element> paths, int offset, String frameColor, String targetColor) {
        assertEquals(frameColor, paths.get(offset).getAttributeNS(ANDROID_NS, "strokeColor"));
        assertEquals("M38,38 L38,72 L72,72",
                paths.get(offset).getAttributeNS(ANDROID_NS, "pathData"));
        assertEquals("12", paths.get(offset).getAttributeNS(ANDROID_NS, "strokeWidth"));
        assertEquals("round", paths.get(offset).getAttributeNS(ANDROID_NS, "strokeLineCap"));
        assertEquals("round", paths.get(offset).getAttributeNS(ANDROID_NS, "strokeLineJoin"));
        assertEquals(targetColor, paths.get(offset + 1).getAttributeNS(ANDROID_NS, "fillColor"));
        assertEquals(
                "M56,30 H70 A6,6 0,0 1,76 36 V52 A6,6 0,0 1,70 58 H56 A6,6 0,0 1,50 52 V36 A6,6 0,0 1,56 30 Z",
                paths.get(offset + 1).getAttributeNS(ANDROID_NS, "pathData"));
    }

    private static List<Element> elements(NodeList nodes) {
        List<Element> elements = new ArrayList<>();
        for (int index = 0; index < nodes.getLength(); index++) {
            Node node = nodes.item(index);
            if (node instanceof Element) {
                elements.add((Element) node);
            }
        }
        return elements;
    }

    private static Document readXml(String path) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        return factory.newDocumentBuilder().parse(new File(path));
    }
}
