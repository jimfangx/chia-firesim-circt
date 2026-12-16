// Inspect the assembled frontend without Reflections' classpath discovery,
// which returns an empty set for the standalone assembly in this checkout.
import java.lang.reflect.Modifier;
import java.util.TreeSet;
import java.util.jar.JarFile;

class ConfigInventory {
    public static void main(String[] args) throws Exception {
        // CDE declares Config inside the Scala config object.
        var base = Class.forName("org.chipsalliance.cde.config$Config", false,
                                 ConfigInventory.class.getClassLoader());
        var names = new TreeSet<String>();
        try (var jar = new JarFile(args[0])) {
            jar.stream().map(e -> e.getName()).filter(n -> n.endsWith(".class") && !n.contains("$"))
                .filter(n -> n.startsWith("chipyard/") || n.startsWith("firechip/chip/") ||
                             n.startsWith("firesim/configs/"))
                .forEach(n -> names.add(n.substring(0, n.length() - 6).replace('/', '.')));
        }
        for (var name : names) {
            try {
                var cls = Class.forName(name, false, ConfigInventory.class.getClassLoader());
                if (!base.isAssignableFrom(cls)) continue;
                boolean noarg = false;
                for (var ctor : cls.getConstructors())
                    noarg |= ctor.getParameterCount() == 0;
                System.out.println(name + "\t" + noarg + "\t" + Modifier.isAbstract(cls.getModifiers()));
            } catch (LinkageError error) {
                throw new IllegalStateException("Cannot inspect " + name, error);
            }
        }
    }
}
